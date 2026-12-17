import type { RequestHandler } from 'express';

/**
 * Every response says `Cache-Control: no-store` by default. Token and profile responses must
 * never sit in a browser, proxy or CDN cache. A route that is safe to cache (the public
 * catalogue, later) sets its own header after this one runs.
 */
export const noStore: RequestHandler = (_req, res, next) => {
  res.setHeader('Cache-Control', 'no-store');
  next();
};
