import type { ErrorRequestHandler, RequestHandler } from 'express';

/**
 * The one error shape every route returns: `{ error: { code, message } }`.
 * `code` is a stable machine word; `message` is short text written by us.
 */
export interface ErrorBody {
  error: { code: string; message: string };
}

export class HttpError extends Error {
  constructor(
    public readonly status: number,
    public readonly publicMessage: string,
    public readonly code: string = status >= 500 ? 'internal_error' : 'request_error',
  ) {
    super(publicMessage);
    this.name = 'HttpError';
  }
}

export function errorBody(code: string, message: string): ErrorBody {
  return { error: { code, message } };
}

/** The 429 for a per-account limit. Same code and wording as the per-IP limiter's answer. */
export const tooManyAttempts = () => new HttpError(429, 'Too many requests, try again later', 'rate_limited');

export const notFound: RequestHandler = (_req, res) => {
  res.status(404).json(errorBody('not_found', 'Route not found'));
};

function statusOf(err: unknown): number {
  if (err instanceof HttpError) return err.status;
  if (typeof err === 'object' && err !== null) {
    const candidate = (err as { status?: unknown; statusCode?: unknown }).status ?? (err as { statusCode?: unknown }).statusCode;
    if (typeof candidate === 'number' && candidate >= 400 && candidate < 600) return candidate;
  }
  return 500;
}

export interface ServerErrorContext {
  requestId?: string;
}

const MAX_STACK_FRAMES = 8;

/**
 * What the default logger records for a 5xx (finding S12): the error's name, its code, the request id and the
 * stack frames. The message line is left out on purpose: library messages can hold user data (a MongoDB
 * duplicate-key message names the key value) or connection details. The request id lets us find the request.
 */
export function describeServerError(err: unknown, context: ServerErrorContext = {}): Record<string, unknown> {
  const isError = err instanceof Error;
  const rawCode = typeof err === 'object' && err !== null ? (err as { code?: unknown }).code : undefined;
  const code = typeof rawCode === 'number' || typeof rawCode === 'string' ? String(rawCode).slice(0, 64) : undefined;
  return {
    event: 'server_error',
    requestId: context.requestId,
    errorName: isError ? err.name : typeof err,
    code,
    stack: isError ? stackFrames(err) : [],
  };
}

/**
 * The "at ..." lines of an error's stack. The message sits at the top of `err.stack`, and a message can hold
 * line breaks and user text that looks like a frame ("\n    at alice@example.com"), so everything up to the end
 * of the message is cut off before the lines are picked.
 */
function stackFrames(err: Error): string[] {
  if (typeof err.stack !== 'string') return [];
  let trace = err.stack;
  if (err.message) {
    const at = trace.indexOf(err.message);
    if (at >= 0) trace = trace.slice(at + err.message.length);
  }
  return trace
    .split('\n')
    .filter((line) => /^\s+at\s/.test(line))
    .slice(0, MAX_STACK_FRAMES)
    .map((line) => line.trim());
}

/** The default sink: one JSON line on stderr, like the security events. */
const logServerError = (err: unknown, context: ServerErrorContext) => {
  console.error(JSON.stringify(describeServerError(err, context)));
};

/**
 * Final error handler. Never sends stack traces, error messages from libraries or internal details.
 * Only HttpError messages (written by us) and generic 4xx text reach the client.
 * `log` gets the original error (and the request id) so a caller can send it to its own sink;
 * the default writes the safe summary from `describeServerError`, not the raw error.
 */
export function createErrorHandler(
  log: (err: unknown, context: ServerErrorContext) => void = logServerError,
): ErrorRequestHandler {
  return (err, _req, res, _next) => {
    const status = statusOf(err);
    if (status >= 500) {
      const requestId = typeof res.locals?.requestId === 'string' ? res.locals.requestId : undefined;
      log(err, { requestId });
    }
    let message: string;
    let code: string;
    if (err instanceof HttpError) {
      message = err.publicMessage;
      code = err.code;
    } else {
      code = status >= 500 ? 'internal_error' : 'request_error';
      if (status === 413) message = 'Request body too large';
      else if (status === 400) message = 'Bad request';
      else if (status >= 500) message = 'Internal server error';
      else message = 'Request failed';
    }
    if (res.headersSent) return;
    res.status(status).json(errorBody(code, message));
  };
}
