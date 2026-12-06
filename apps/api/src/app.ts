import type { Catalogue } from '@nutritale/catalogue-search';
import cors from 'cors';
import express, { type Express } from 'express';
import helmet from 'helmet';
import type { Env } from './env.js';
import { createErrorHandler, notFound, type ServerErrorContext } from './errors.js';
import { DEFAULT_DELETE_THROTTLE, DEFAULT_LOGIN_THROTTLE, createFailureThrottle, type ThrottleSettings } from './http/failureThrottle.js';
import { noStore } from './http/noStore.js';
import { limiter } from './http/rateLimit.js';
import { requestId } from './http/requestId.js';
import { consoleSecuritySink, type SecuritySink } from './http/securityLog.js';
import { authRouter, type RouteDeps } from './routes/auth.js';
import { catalogueRouter } from './routes/catalogue.js';
import { meRouter } from './routes/me.js';
import { createMemoryRepos } from './storage/memory.js';
import type { Repos } from './storage/types.js';

export type AppConfig = Pick<
  Env,
  | 'CORS_ORIGINS'
  | 'RATE_LIMIT_WINDOW_MS'
  | 'RATE_LIMIT_MAX'
  | 'AUTH_RATE_LIMIT_WINDOW_MS'
  | 'AUTH_RATE_LIMIT_MAX'
  | 'CATALOGUE_RATE_LIMIT_WINDOW_MS'
  | 'CATALOGUE_RATE_LIMIT_MAX'
  | 'JSON_BODY_LIMIT'
  | 'JWT_SECRET'
> &
  Partial<Pick<Env, 'TRUST_PROXY'>>;

export interface AppOptions {
  /** Storage. Defaults to fresh in-memory repositories (tests). `server.ts` always passes them. */
  repos?: Repos;
  /** Ingredient catalogue. Defaults to the seed in @nutritale/catalogue-search. */
  catalogue?: Catalogue;
  /** Clock, so tests can expire tokens. */
  now?: () => Date;
  /** Extra routes, mounted before the 404 and error handlers (used by tests). */
  extend?: (app: Express) => void;
  /** Receives every 5xx error and its request id. Defaults to one JSON line on stderr without the error message (finding S12). */
  logError?: (err: unknown, context: ServerErrorContext) => void;
  /** Receives security events (failed logins, refresh-token reuse, account deletion). Defaults to one JSON line each on stderr. */
  onSecurityEvent?: SecuritySink;
  /** Per-account attempt limits for login and for the delete-account password check. Tests shorten them. */
  throttles?: { login?: Partial<ThrottleSettings>; deleteMe?: Partial<ThrottleSettings> };
}

export function createApp(config: AppConfig, options: AppOptions = {}): Express {
  const repos = options.repos ?? createMemoryRepos();
  const now = options.now ?? (() => new Date());
  const deps: RouteDeps = {
    repos,
    secret: config.JWT_SECRET,
    now,
    security: options.onSecurityEvent ?? consoleSecuritySink,
    loginThrottle: createFailureThrottle({ ...DEFAULT_LOGIN_THROTTLE, ...options.throttles?.login, now }),
    deleteThrottle: createFailureThrottle({ ...DEFAULT_DELETE_THROTTLE, ...options.throttles?.deleteMe, now }),
  };

  const app = express();
  app.disable('x-powered-by');
  // Responses are never cached (see noStore), so ETags only add fingerprinting.
  app.set('etag', false);
  // Exact hop count for the host, never `true` (finding S1). 0 keeps today's behaviour: trust no proxy.
  if (config.TRUST_PROXY) app.set('trust proxy', config.TRUST_PROXY);
  app.use(requestId);
  app.use(helmet());
  app.use(noStore);
  app.use(
    cors({
      origin(origin, callback) {
        // Requests without an Origin header (curl, server-to-server, mobile apps) are allowed.
        if (!origin || config.CORS_ORIGINS.includes(origin)) callback(null, true);
        else callback(null, false);
      },
      exposedHeaders: ['X-Request-Id'],
    }),
  );
  app.use(limiter(config.RATE_LIMIT_WINDOW_MS, config.RATE_LIMIT_MAX));
  app.use(express.json({ limit: config.JSON_BODY_LIMIT }));

  app.get('/health', (_req, res) => {
    res.json({ status: 'ok' });
  });

  app.use('/auth', authRouter(deps, limiter(config.AUTH_RATE_LIMIT_WINDOW_MS, config.AUTH_RATE_LIMIT_MAX)));
  app.use('/me', meRouter(deps));
  app.use('/catalogue', catalogueRouter(limiter(config.CATALOGUE_RATE_LIMIT_WINDOW_MS, config.CATALOGUE_RATE_LIMIT_MAX), options.catalogue));

  options.extend?.(app);

  app.use(notFound);
  app.use(createErrorHandler(options.logError));
  return app;
}
