import { createHash } from 'node:crypto';

/**
 * Per-account attempt limit, on top of the per-IP limiters. The per-IP limiters stop one
 * machine; this stops many machines guessing one account's password.
 *
 * How it is used: call `record` BEFORE checking the password (in the same synchronous step as
 * `blockedForMs`, so parallel guesses cannot slip past the check), then `reset` when the
 * password was right. The count is in process memory: with more than one API instance each
 * counts separately (same limit as the other limiters), and a restart clears it.
 *
 * Trade-off, on purpose: someone who knows an email can block that account's logins for one
 * window by sending wrong passwords. The block is short, it ends on its own, and the 429 never
 * says whether the account exists.
 */

export interface ThrottleSettings {
  /** Attempts allowed per window before the key is blocked. */
  max: number;
  windowMs: number;
}

export const DEFAULT_LOGIN_THROTTLE: ThrottleSettings = { max: 10, windowMs: 15 * 60 * 1000 };
export const DEFAULT_DELETE_THROTTLE: ThrottleSettings = { max: 5, windowMs: 15 * 60 * 1000 };

export interface FailureThrottle {
  /** Milliseconds until this key may try again; 0 when it is not blocked. */
  blockedForMs(key: string): number;
  /** Counts one attempt for this key. */
  record(key: string): void;
  /** Forgets the key (after a correct password). */
  reset(key: string): void;
}

interface Entry {
  count: number;
  resetAt: number;
}

const DEFAULT_MAX_KEYS = 10_000;

export function createFailureThrottle(options: ThrottleSettings & { now: () => Date; maxKeys?: number }): FailureThrottle {
  const { max, windowMs, now } = options;
  const maxKeys = options.maxKeys ?? DEFAULT_MAX_KEYS;
  const entries = new Map<string, Entry>();
  // Keys are hashed so a long input cannot make the map hold long strings.
  const idOf = (key: string) => createHash('sha256').update(key).digest('base64url');

  function live(id: string, at: number): Entry | undefined {
    const entry = entries.get(id);
    if (entry && entry.resetAt <= at) {
      entries.delete(id);
      return undefined;
    }
    return entry;
  }

  return {
    blockedForMs(key) {
      const at = now().getTime();
      const entry = live(idOf(key), at);
      return entry && entry.count >= max ? entry.resetAt - at : 0;
    },
    record(key) {
      const at = now().getTime();
      const id = idOf(key);
      const entry = live(id, at);
      if (entry) {
        entry.count += 1;
        return;
      }
      if (entries.size >= maxKeys) {
        // Memory stays bounded: drop expired keys first, then the oldest one.
        for (const [k, v] of entries) if (v.resetAt <= at) entries.delete(k);
        if (entries.size >= maxKeys) {
          const oldest = entries.keys().next().value;
          if (oldest !== undefined) entries.delete(oldest);
        }
      }
      entries.set(id, { count: 1, resetAt: at + windowMs });
    },
    reset(key) {
      entries.delete(idOf(key));
    },
  };
}
