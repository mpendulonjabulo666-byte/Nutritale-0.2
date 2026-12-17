import { createHmac } from 'node:crypto';
import type { Response } from 'express';

/**
 * Security events: one JSON line each, for the host's log viewer. They say WHAT happened and
 * to WHOM (an internal user id, or a keyed hash of an email), never the email, the password,
 * a token or the client's IP address (the host's own request log has the IP, and the request id
 * ties the two together). Writing these into a database collection is a later step and needs the
 * owner's yes for Atlas.
 */

export type SecurityEventName =
  | 'login_failed'
  | 'login_blocked'
  | 'refresh_reuse_detected'
  | 'delete_password_failed'
  | 'delete_blocked'
  | 'account_deleted';

export interface SecurityEvent {
  event: SecurityEventName;
  requestId?: string;
  /** Internal user id. Only where the caller is already signed in or the token names the user. */
  userId?: string;
  /** Keyed hash of an email (see `subjectOf`). Lets repeated attacks on one account show up. */
  subject?: string;
}

export type SecuritySink = (event: SecurityEvent) => void;

export const consoleSecuritySink: SecuritySink = (event) => {
  console.warn(JSON.stringify({ level: 'security', at: new Date().toISOString(), ...event }));
};

/**
 * Pseudonym for an email in the logs: HMAC-SHA-256 keyed with the server secret, first 12 hex
 * characters. Without the secret nobody can check a guessed email against the logs.
 */
export function subjectOf(secret: string, email: string): string {
  return createHmac('sha256', secret).update(`log-subject:${email.toLowerCase()}`).digest('hex').slice(0, 12);
}

export function logSecurity(sink: SecuritySink, res: Response, event: SecurityEventName, extra: { userId?: string; subject?: string } = {}): void {
  const requestId = typeof res.locals.requestId === 'string' ? res.locals.requestId : undefined;
  sink({ event, requestId, ...extra });
}
