import request from 'supertest';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { createApp } from '../app.js';
import { describeServerError, HttpError } from '../errors.js';
import { testConfig as config } from './helpers.js';

// Finding S12: the default 5xx log line must not carry the error message, because library messages can hold
// user data (a duplicate-key message names the value) or connection details.

const SECRET_MESSAGE = 'duplicate key: email alice@example.com, uri mongodb://user:hunter2@host/db';

function appWithDefaultLogger() {
  return createApp(config, {
    extend(app) {
      app.get('/boom', () => {
        throw new Error(SECRET_MESSAGE);
      });
      app.get('/mongo', () => {
        throw Object.assign(new Error(SECRET_MESSAGE), { name: 'MongoServerError', code: 11000 });
      });
      app.get('/teapot', () => {
        throw new HttpError(418, 'Short and stout');
      });
    },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe('describeServerError', () => {
  it('keeps name, code and stack frames, and drops the message', () => {
    const err = Object.assign(new Error(SECRET_MESSAGE), { name: 'MongoServerError', code: 11000 });
    const out = describeServerError(err, { requestId: 'req-1' });
    expect(out).toMatchObject({ event: 'server_error', requestId: 'req-1', errorName: 'MongoServerError', code: '11000' });
    const text = JSON.stringify(out);
    expect(text).not.toContain('alice@example.com');
    expect(text).not.toContain('hunter2');
    expect(text).not.toContain('duplicate key');
    const stack = out.stack as string[];
    expect(stack.length).toBeGreaterThan(0);
    expect(stack.length).toBeLessThanOrEqual(8);
    expect(stack.every((line) => line.startsWith('at '))).toBe(true);
  });

  it('does not let user text in a multi-line message pass as stack frames', () => {
    const err = new Error('duplicate key\n    at alice@example.com (steal.ts:1:1)\n    at hunter2 (x:2:2)');
    const out = describeServerError(err);
    const text = JSON.stringify(out);
    expect(text).not.toContain('alice@example.com');
    expect(text).not.toContain('hunter2');
    const stack = out.stack as string[];
    expect(stack.length).toBeGreaterThan(0);
    expect(stack.every((line) => line.startsWith('at ') && !line.includes('steal.ts'))).toBe(true);
  });

  it('handles things that are not Error objects', () => {
    expect(describeServerError('a plain string with alice@example.com')).toEqual({
      event: 'server_error',
      requestId: undefined,
      errorName: 'string',
      code: undefined,
      stack: [],
    });
    expect(describeServerError(undefined)).toMatchObject({ errorName: 'undefined', stack: [] });
  });

  it('cuts an oversized code to 64 characters', () => {
    const out = describeServerError(Object.assign(new Error('x'), { code: 'C'.repeat(500) }));
    expect((out.code as string).length).toBe(64);
  });
});

describe('default 5xx logger in the running app', () => {
  it('writes one JSON line with the request id and without the message', async () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {});
    const res = await request(appWithDefaultLogger()).get('/mongo');
    expect(res.status).toBe(500);
    expect(res.body).toEqual({ error: { code: 'internal_error', message: 'Internal server error' } });
    expect(spy).toHaveBeenCalledOnce();
    const line = spy.mock.calls[0]?.[0];
    expect(typeof line).toBe('string');
    expect(line).not.toContain('alice@example.com');
    expect(line).not.toContain('hunter2');
    expect(line).not.toContain('duplicate key');
    const parsed = JSON.parse(line as string) as Record<string, unknown>;
    expect(parsed).toMatchObject({ event: 'server_error', errorName: 'MongoServerError', code: '11000' });
    expect(parsed.requestId).toBe(res.headers['x-request-id']);
    expect(Array.isArray(parsed.stack)).toBe(true);
  });

  it('does not log 4xx answers', async () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {});
    const res = await request(appWithDefaultLogger()).get('/teapot');
    expect(res.status).toBe(418);
    expect(spy).not.toHaveBeenCalled();
  });

  it('still hands the original error and the request id to a custom logError', async () => {
    const logError = vi.fn();
    const app = createApp(config, {
      logError,
      extend(a) {
        a.get('/boom', () => {
          throw new Error(SECRET_MESSAGE);
        });
      },
    });
    const res = await request(app).get('/boom');
    expect(logError).toHaveBeenCalledOnce();
    const [err, context] = logError.mock.calls[0] as [Error, { requestId?: string }];
    expect(err.message).toBe(SECRET_MESSAGE);
    expect(context.requestId).toBe(res.headers['x-request-id']);
  });
});
