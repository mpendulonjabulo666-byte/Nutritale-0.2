import { createHash } from 'node:crypto';
import request from 'supertest';
import { describe, expect, it } from 'vitest';
import { createFailureThrottle } from '../http/failureThrottle.js';
import { subjectOf } from '../http/securityLog.js';
import { expectCleanError, TEST_SECRET } from './helpers.js';
import { bearer, PASSWORD, setup } from './setup.js';

/**
 * Hardening added after the 6 Dec 2026 review (docs/SECURITY_PLAN_V1.md):
 * no-store caching, a per-account login limit, a per-user limit on the delete-account password
 * check, and security events that carry no secrets.
 */

type App = ReturnType<typeof setup>['app'];
const WINDOW_MS = 15 * 60 * 1000;

const wrongLogin = (app: App, email: string, n = 0) => request(app).post('/auth/login').send({ email, password: `wrong-password-${n}` });
const rightLogin = (app: App, email: string) => request(app).post('/auth/login').send({ email, password: PASSWORD });

describe('responses are never cached', () => {
  it('sends Cache-Control: no-store and no ETag on success, auth failure, 404 and 429', async () => {
    const t = setup({ RATE_LIMIT_MAX: 40 });
    const u = await t.register();
    const responses = [
      await request(t.app).get('/health'),
      await rightLogin(t.app, u.email), // carries tokens
      await wrongLogin(t.app, u.email),
      await request(t.app).get('/me').set(bearer(u.accessToken)), // carries the profile
      await request(t.app).get('/me'),
      await request(t.app).get('/no-such-route'),
      await request(t.app).get('/catalogue/search?q=flour'),
    ];
    for (const [i, res] of responses.entries()) {
      expect(res.headers['cache-control'], `response ${i} (status ${res.status})`).toBe('no-store');
      expect(res.headers['etag'], `response ${i} (status ${res.status})`).toBeUndefined();
    }
  });

  it('also on the limiter 429', async () => {
    const t = setup({ RATE_LIMIT_MAX: 1 });
    await request(t.app).get('/health');
    const res = await request(t.app).get('/health');
    expectCleanError(res, 429, 'rate_limited');
    expect(res.headers['cache-control']).toBe('no-store');
  });
});

describe('POST /auth/login: limit per account', () => {
  it('blocks the account after 10 attempts, even for the right password, then frees it when the window ends', async () => {
    const t = setup();
    const u = await t.register();
    for (let i = 0; i < 10; i++) expectCleanError(await wrongLogin(t.app, u.email, i), 401, 'invalid_credentials');

    const blocked = await rightLogin(t.app, u.email);
    expectCleanError(blocked, 429, 'rate_limited');
    const retryAfter = Number(blocked.headers['retry-after']);
    expect(retryAfter).toBeGreaterThan(0);
    expect(retryAfter).toBeLessThanOrEqual(WINDOW_MS / 1000);

    t.advance(WINDOW_MS - 1000);
    expectCleanError(await rightLogin(t.app, u.email), 429, 'rate_limited'); // 1 s early
    t.advance(1000);
    expect((await rightLogin(t.app, u.email)).status).toBe(200);
  });

  it('a correct password clears the count', async () => {
    const t = setup();
    const u = await t.register();
    for (let i = 0; i < 9; i++) await wrongLogin(t.app, u.email, i);
    expect((await rightLogin(t.app, u.email)).status).toBe(200);
    for (let i = 0; i < 9; i++) expectCleanError(await wrongLogin(t.app, u.email, i), 401, 'invalid_credentials');
  });

  it('counts a burst of parallel guesses: exactly 10 get an answer, the rest get 429', async () => {
    const t = setup();
    const u = await t.register();
    // A real database answers after a delay. Slow the lookup down so this test would catch a limit
    // that counts only after the lookup (parallel guesses would all pass the check first).
    const findByEmail = t.repos.users.findByEmail.bind(t.repos.users);
    t.repos.users.findByEmail = async (email) => {
      await new Promise((resolve) => setTimeout(resolve, 25));
      return findByEmail(email);
    };
    const results = await Promise.all(Array.from({ length: 15 }, (_, i) => wrongLogin(t.app, u.email, i)));
    const statuses = results.map((r) => r.status).sort();
    expect(statuses.filter((s) => s === 401)).toHaveLength(10);
    expect(statuses.filter((s) => s === 429)).toHaveLength(5);
  });

  it('answers an unknown email the same way (a 429 does not reveal whether the account exists)', async () => {
    const t = setup();
    const known = await t.register();
    const unknown = 'nobody@example.test';
    for (let i = 0; i < 10; i++) {
      await wrongLogin(t.app, known.email, i);
      await wrongLogin(t.app, unknown, i);
    }
    const a = await wrongLogin(t.app, known.email);
    const b = await wrongLogin(t.app, unknown);
    expectCleanError(a, 429, 'rate_limited');
    expectCleanError(b, 429, 'rate_limited');
    expect(a.body).toEqual(b.body);
  });

  it('counts the same account under any capitalisation, and does not touch other accounts', async () => {
    const t = setup();
    const mixed = await t.register('Mixed.Case@Example.test');
    const other = await t.register();
    for (let i = 0; i < 5; i++) await wrongLogin(t.app, 'mixed.case@example.test', i);
    for (let i = 5; i < 10; i++) await wrongLogin(t.app, 'MIXED.CASE@EXAMPLE.TEST', i);
    expectCleanError(await rightLogin(t.app, mixed.email), 429, 'rate_limited');
    expect((await rightLogin(t.app, other.email)).status).toBe(200);
  });

  it('can be set shorter for a deployment or a test', async () => {
    const t = setup({}, { throttles: { login: { max: 2 } } });
    const u = await t.register();
    await wrongLogin(t.app, u.email, 1);
    await wrongLogin(t.app, u.email, 2);
    expectCleanError(await rightLogin(t.app, u.email), 429, 'rate_limited');
  });
});

describe('DELETE /me: limit on password guesses per user', () => {
  it('blocks after 5 wrong passwords, keeps the account, and frees it when the window ends', async () => {
    const t = setup();
    const u = await t.register();
    for (let i = 0; i < 5; i++) {
      expectCleanError(await request(t.app).delete('/me').set(bearer(u.accessToken)).send({ password: `wrong-${i}` }), 403, 'password_incorrect');
    }
    const blocked = await request(t.app).delete('/me').set(bearer(u.accessToken)).send({ password: PASSWORD });
    expectCleanError(blocked, 429, 'rate_limited');
    expect(Number(blocked.headers['retry-after'])).toBeGreaterThan(0);
    expect((await request(t.app).get('/me').set(bearer(u.accessToken))).status).toBe(200); // still there

    t.advance(WINDOW_MS);
    // 15 minutes later the access token (15 min) has expired: sign in again, then delete.
    const again = await rightLogin(t.app, u.email);
    const del = await request(t.app).delete('/me').set(bearer(again.body.accessToken)).send({ password: PASSWORD });
    expect(del.status).toBe(204);
  });

  it("one user's wrong guesses do not block another user", async () => {
    const t = setup();
    const a = await t.register();
    const b = await t.register();
    for (let i = 0; i < 6; i++) await request(t.app).delete('/me').set(bearer(a.accessToken)).send({ password: `wrong-${i}` });
    const res = await request(t.app).delete('/me').set(bearer(b.accessToken)).send({ password: PASSWORD });
    expect(res.status).toBe(204);
  });

  it('a body that fails validation does not use up a guess', async () => {
    const t = setup();
    const u = await t.register();
    for (let i = 0; i < 6; i++) expectCleanError(await request(t.app).delete('/me').set(bearer(u.accessToken)).send({ password: '' }), 400, 'validation_error');
    expect((await request(t.app).delete('/me').set(bearer(u.accessToken)).send({ password: PASSWORD })).status).toBe(204);
  });
});

describe('security events', () => {
  it('records a failed login with a keyed pseudonym and the request id, and nothing secret', async () => {
    const t = setup();
    const u = await t.register();
    const res = await wrongLogin(t.app, u.email, 7);
    expect(t.events).toHaveLength(1);
    const e = t.events[0]!;
    expect(e.event).toBe('login_failed');
    expect(e.requestId).toBe(res.headers['x-request-id']);
    expect(e.subject).toMatch(/^[0-9a-f]{12}$/);
    expect(e.subject).toBe(subjectOf(TEST_SECRET, u.email));
    const text = JSON.stringify(t.events);
    for (const secret of [u.email, 'wrong-password-7', PASSWORD, u.accessToken, u.refreshToken]) expect(text).not.toContain(secret);
  });

  it('the pseudonym ignores capitalisation, differs per email and is not a plain hash of the email', () => {
    expect(subjectOf(TEST_SECRET, 'A@Example.test')).toBe(subjectOf(TEST_SECRET, 'a@example.test'));
    expect(subjectOf(TEST_SECRET, 'a@example.test')).not.toBe(subjectOf(TEST_SECRET, 'b@example.test'));
    expect(subjectOf(TEST_SECRET, 'a@example.test')).not.toBe(subjectOf('another-secret-that-is-long-enough-0123456789', 'a@example.test'));
    const plain = createHash('sha256').update('a@example.test').digest('hex').slice(0, 12);
    expect(subjectOf(TEST_SECRET, 'a@example.test')).not.toBe(plain);
  });

  it('records a blocked login', async () => {
    const t = setup({}, { throttles: { login: { max: 1 } } });
    const u = await t.register();
    await wrongLogin(t.app, u.email);
    await rightLogin(t.app, u.email);
    expect(t.events.map((e) => e.event)).toEqual(['login_failed', 'login_blocked']);
  });

  it('records refresh-token reuse with the user id and without the token', async () => {
    const t = setup();
    const u = await t.register();
    const first = await request(t.app).post('/auth/refresh').send({ refreshToken: u.refreshToken });
    expect(first.status).toBe(200);
    expectCleanError(await request(t.app).post('/auth/refresh').send({ refreshToken: u.refreshToken }), 401, 'invalid_refresh_token');
    expect(t.events).toHaveLength(1);
    expect(t.events[0]).toMatchObject({ event: 'refresh_reuse_detected', userId: u.id });
    const text = JSON.stringify(t.events);
    expect(text).not.toContain(u.refreshToken);
    expect(text).not.toContain(first.body.refreshToken);
  });

  it('records delete attempts: wrong password, blocked, and the deletion itself', async () => {
    const t = setup({}, { throttles: { deleteMe: { max: 2 } } });
    const u = await t.register();
    await request(t.app).delete('/me').set(bearer(u.accessToken)).send({ password: 'wrong' });
    await request(t.app).delete('/me').set(bearer(u.accessToken)).send({ password: PASSWORD }); // 2nd attempt, correct
    expect(t.events.map((e) => e.event)).toEqual(['delete_password_failed', 'account_deleted']);
    expect(t.events.every((e) => e.userId === u.id)).toBe(true);

    const t2 = setup({}, { throttles: { deleteMe: { max: 1 } } });
    const v = await t2.register();
    await request(t2.app).delete('/me').set(bearer(v.accessToken)).send({ password: 'wrong' });
    await request(t2.app).delete('/me').set(bearer(v.accessToken)).send({ password: PASSWORD });
    expect(t2.events.map((e) => e.event)).toEqual(['delete_password_failed', 'delete_blocked']);
  });

  it('stays quiet on normal use', async () => {
    const t = setup();
    const u = await t.register();
    const login = await rightLogin(t.app, u.email);
    await request(t.app).post('/auth/refresh').send({ refreshToken: login.body.refreshToken });
    await request(t.app).get('/me').set(bearer(login.body.accessToken));
    expect(t.events).toEqual([]);
  });
});

describe('createFailureThrottle', () => {
  const clock = (start = '2026-12-06T10:00:00Z') => {
    const c = { at: new Date(start) };
    return { now: () => c.at, advance: (ms: number) => (c.at = new Date(c.at.getTime() + ms)) };
  };

  it('blocks at max, reports the time left, and frees the key when the window ends', () => {
    const c = clock();
    const th = createFailureThrottle({ max: 2, windowMs: 1000, now: c.now });
    th.record('a');
    expect(th.blockedForMs('a')).toBe(0);
    th.record('a');
    expect(th.blockedForMs('a')).toBe(1000);
    c.advance(400);
    expect(th.blockedForMs('a')).toBe(600);
    c.advance(600);
    expect(th.blockedForMs('a')).toBe(0);
  });

  it('reset forgets a key and keys are independent', () => {
    const th = createFailureThrottle({ max: 1, windowMs: 1000, now: () => new Date('2026-12-06T10:00:00Z') });
    th.record('a');
    th.record('b');
    th.reset('a');
    expect(th.blockedForMs('a')).toBe(0);
    expect(th.blockedForMs('b')).toBe(1000);
  });

  it('keeps memory bounded: when full it drops the oldest key', () => {
    const th = createFailureThrottle({ max: 1, windowMs: 1000, maxKeys: 2, now: () => new Date('2026-12-06T10:00:00Z') });
    th.record('a');
    th.record('b');
    th.record('c');
    expect(th.blockedForMs('a')).toBe(0); // dropped
    expect(th.blockedForMs('b')).toBe(1000);
    expect(th.blockedForMs('c')).toBe(1000);
  });
});
