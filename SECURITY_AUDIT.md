# SECURITY_AUDIT.md

MongoDB, API security and Postman test results.

**Status: STARTED 22 Nov 2026.** Checked locally so far: the API skeleton's middleware (section 3.1), and on 22 Nov 2026 the J07a auth, user and catalogue routes with in-memory storage (section 3.2, vitest and newman; no database, nothing deployed). Every other result below is NOT RUN. Do not change a result unless you ran the check in the current session and can quote the output.

Rules for this file:
1. HTTP 200 does not mean secure. A secure endpoint also refuses the wrong caller, the wrong data and too many requests.
2. Postman tests the controls. The controls themselves live in the API code.
3. No secret, key, token or connection string with a password goes in this file, in Postman collections, or in git. Postman environments hold only test values.
4. Fix a failed check before marking the endpoint complete. Record the fix and re-run the check.

---

## 1. Known so far (planning notes, 22 Nov 2026)

| Area | State |
|---|---|
| Atlas cluster | Checked 22 Nov 2026 (read-only). Project "Nutritale", cluster `Nutritale`, free tier, Cape Town, empty (system databases only). An older project "Project 0" holds an unused sample-data cluster. |
| Atlas database users | Checked 22 Nov 2026: owner-level `atlasAdmin` user (not for the app), and `nutritale_app` created 22 Nov 2026 with `readWrite@nutritale` on one cluster (seen in the Atlas UI). Connection with this user NOT yet tested. Password is only in the owner's local `.env`. |
| Atlas network access list | Checked 22 Nov 2026: one single-IP entry (from Atlas auto setup), nothing open to everyone. Home and mobile IPs change, so the owner's own access may break. A server needs its own entry. |
| Postman | Checked 22 Nov 2026: still not reachable from the planning session (no Postman tool, no Postman CLI installed there). Inspect it from the owner's terminal. |
| Atlas backups and encryption settings | UNKNOWN. Check the free-tier terms. |
| Postman workspace | UNKNOWN. Not inspected yet. |
| Repository visibility | Public. Secrets must never be committed. |
| Legacy NutriTale carry-over items to verify | Rotate any key that was ever exposed in chat or code; delete leftover test pages such as `t.php`; take a database export before any migration; keep PayFast merchant ID, key and passphrase only in `config.local.php`. |

## 2. MongoDB security checklist (all NOT STARTED)
- [ ] App connects with its own least-privilege user (readWrite on one database only). User exists; connection not tested yet.
- [ ] Admin or Atlas-owner credentials never used by the app
- [ ] Network access list has no allow-everyone entry
- [ ] TLS in transit confirmed
- [ ] Connection string only in an environment variable, never committed
- [ ] Schema validation on every collection
- [ ] Unique indexes where duplicates must not exist
- [ ] Query construction safe against NoSQL injection (no raw user objects in queries)
- [ ] Every query filtered by the signed-in user's id (ownership)
- [ ] Backups and restore tested (what the free tier offers is UNKNOWN)

## 3. API security checklist (all NOT STARTED)
| Control | Built | Tested |
|---|---|---|
| Argon2id password hashing | Built (`@node-rs/argon2`, m=19456, t=2, p=1) | PASS, 22 Nov 2026 (see 3.2) |
| Short-lived access tokens | Built (HS256 JWT, 15 min, `jose`) | PASS, 22 Nov 2026 (see 3.2) |
| Refresh-token rotation and revocation | Built (SHA-256 hash stored, 30 days, family revoked on reuse) | PASS, 22 Nov 2026 (see 3.2) |
| Logout invalidates tokens | Built (revokes the session; access tokens check the session) | PASS, 22 Nov 2026 (see 3.2) |
| Account recovery with expiring, single-use link | NOT STARTED | NOT RUN |
| Reset and payment links built from a fixed configured base URL, never the request's Host header | NOT STARTED | NOT RUN |
| Role-based access control | NOT STARTED | NOT RUN |
| Ownership checks (no insecure direct object references) | Built for `/me` routes (user id only from the token; no route takes one) | PASS, 22 Nov 2026 (see 3.2) |
| Premium entitlement checked on the server | NOT STARTED | NOT RUN |
| Input validation on every endpoint (shared schemas) | Built for every current route (zod `.strict()`, `apps/api/src/routes/schemas.ts`) | PASS, 22 Nov 2026 (see 3.2) |
| Rate limiting (login, reset, chat, import) | Global limit, plus a tighter shared limit for register, login and refresh, plus a catalogue limit (per IP, in-process store). Reset, chat, import: no such routes yet. | Global: PASS (3.1, 3.2). Auth and catalogue: PASS, 22 Nov 2026 (see 3.2). Per account (added 6 Dec 2026: login 10 attempts per 15 min per email, `DELETE /me` password check 5 per 15 min per user, in-process): PASS, 6 Dec 2026 (see 3.3) |
| Request size limits | Built (`express.json` limit from `JSON_BODY_LIMIT`) | PASS, 22 Nov 2026 (see 3.1) |
| CORS limited to known origins | Built (allow-list from `CORS_ORIGINS`) | PASS, 22 Nov 2026 (see 3.1) |
| Secure HTTP headers | Built (`helmet`, `x-powered-by` off) | PASS, 22 Nov 2026 (see 3.1) |
| Responses are not cached (tokens, profile) | Built 6 Dec 2026: `Cache-Control: no-store` on every response, ETags off | PASS, 6 Dec 2026 (see 3.3) |
| Error responses leak no internals | Built (central error handler, one shape `{ error: { code, message } }`, `X-Request-Id` header) | PASS for 400, 404, 413 (3.1) and for 400, 401, 403, 404, 409, 429 on the J07a routes, 22 Nov 2026 (see 3.2). S2 fixed. |
| Audit log for sensitive actions | PARTLY built, 6 Dec 2026: security events (`login_failed`, `login_blocked`, `refresh_reuse_detected`, `delete_password_failed`, `delete_blocked`, `account_deleted`) as one JSON line each on stderr. NOT stored in a database, no retention, no viewer. | Events: PASS, 6 Dec 2026 (see 3.3). Stored audit log: NOT RUN |
| HTTPS only in production | NOT STARTED | NOT RUN |
| Food chat limited to food topics, with a general-information health note | NOT STARTED | NOT RUN |
| Agent (Vex) access through typed tools with their own permissions | NOT STARTED | NOT RUN |

### 3.1 Evidence: local probe of the API skeleton, 22 Nov 2026
Method: a script called `createApp(loadEnv({...}))` from `apps/api/src`, listened on a random local port and sent real HTTP requests with `fetch` (Node 24.19.0). Test values only: `CORS_ORIGINS=http://localhost:3000`, `JSON_BODY_LIMIT=1kb`, rate limit per 60 s. Not Postman (the Postman connection failed in this session). Two runs: run 1 with `RATE_LIMIT_MAX=5` gave every line below except the 413 and rate-limit lines; run 2 with `RATE_LIMIT_MAX=7` gave those two (in run 1 the limit was reached before the oversized-body request). The rate-limit line's label comes from the script; in run 2 the 429 started at request 8, i.e. after 7 allowed requests, with a different spoofed `X-Forwarded-For` on each. Output lines (CSP shortened with `...`):
```
PASS  GET /health 200  [200]
PASS  no x-powered-by
PASS  helmet header content-security-policy  [default-src 'self';base-uri 'self';...;object-src 'none';script-src 'self';...]
PASS  helmet header strict-transport-security  [max-age=31536000; includeSubDomains]
PASS  helmet header x-content-type-options  [nosniff]
PASS  helmet header x-frame-options  [SAMEORIGIN]
PASS  helmet header referrer-policy  [no-referrer]
PASS  unknown route 404 JSON  [{"error":{"code":"not_found","message":"Route not found"}}]
PASS  allowed origin gets CORS header  [http://localhost:3000]
PASS  other origin gets no CORS header  [none]
PASS  malformed JSON -> 400, no stack  [400 {"error":{"code":"request_error","message":"Bad request"}}]
PASS  oversized body -> 413  [413 {"error":{"code":"request_error","message":"Request body too large"}}]
PASS  rate limit hits 429 by request 6, even with spoofed X-Forwarded-For  [200,429,429,429]
```
With `RATE_LIMIT_MAX=5` the same run returned `429 Too many requests, please try again later.` as plain text (finding S2). Invalid `PORT=0` stopped start-up with `Invalid environment: PORT: Too small: expected number to be >=1`, naming the variable and not printing values.
Unit tests: `npm test -w @nutritale/api` → `Tests 12 passed (12)`.

### 3.2 Evidence: J07a routes, 22 Nov 2026
Method: `npm test -w @nutritale/api` (vitest + supertest against `createApp` with in-memory repositories and a test clock), then newman 6.2.3 against a local `STORAGE=memory` server started fresh for each collection (`AUTH_RATE_LIMIT_MAX=40`, `CATALOGUE_RATE_LIMIT_MAX=60`, `RATE_LIMIT_MAX=300`, throw-away random `JWT_SECRET`). Not the Postman app. No MongoDB.

vitest, `apps/api`:
```
 Test Files  6 passed (6)
      Tests  106 passed | 4 skipped (110)
```
Per file: `security-matrix.test.ts` 48 (44 passed, 4 skipped as not applicable: cases 7, 8, 9 on `GET /me`, case 8 on `POST /auth/logout`), `auth.test.ts` 24, `catalogue.test.ts` 15, `me.test.ts` 8, `app.test.ts` 9, `env.test.ts` 6.
Test names quoted for the rows above (all passed):
- `stores an Argon2id hash, not the password` (hash matches `$argon2id$v=19$m=19456,t=2,p=1$`)
- `case 3: expired access token is 401` (each protected route, clock moved 15 min 1 s)
- `rotates: returns a new pair and revokes the old refresh token`; `reuse of a revoked token revokes the whole session family`; `refuses an expired refresh token (after 30 days)`
- `revokes the session: the access token and the refresh token stop working at once`
- `case 6: another user's record cannot be reached`
- `gives the same status and body for an unknown email and a wrong password (no enumeration)`
- `has a tighter rate limit than the global one, shared with register and refresh`; `has its own rate limit with a JSON 429`; `case 11: rate limit returns 429 in the JSON error shape`
- `case 12: error bodies leak nothing and carry a request id`

newman summaries (every run `exit 0`):
```
01-authentication       requests 50   test-scripts 52   assertions 146   failed 0
02-user-management      requests 300  test-scripts 58   assertions 156   failed 0
04-ingredient-matching  requests 61   test-scripts 32   assertions 82    failed 0
```
Rate-limit lines from the runs: `Pass  rate limit reached: 429 after 24 extra requests` (auth), `... after 271 extra requests` (global, `/me`), `... after 45 extra requests` (catalogue), each followed by `Pass  429 uses the JSON error shape`. Request counts include the requests those rate-limit scripts send.

### 3.3 Evidence: V1 security review, 6 Dec 2026
Method: two throw-away probe scripts (not committed) called `createApp` with in-memory storage, listened on a random local port and sent real HTTP requests with `node:http` (Node v22.23.5), test values only. Branch `fix/security-v1a`, built on `fix/j07a`. Nothing was sent to Atlas or any host. The 20 tests in `hardening.test.ts` re-check the fixes on every run.

Before the fixes (probe on `fix/j07a`):
```
22 paths x GET POST PUT PATCH OPTIONS HEAD TRACE: every unknown path -> 404 not_found (/admin /api /graphql /metrics /.env /.git/config /package.json ...)
DELETE on every path, with a body and Content-Length -> 404 not_found
  (the first run showed 400 with an empty body: my probe sent a body without Content-Length; it was not the API)
auth failures on GET /me: no header / Basic / garbage / alg none / lowercase scheme -> 401 unauthorized, 69 bytes each
refresh: first 200 | reuse of old token 401 invalid_refresh_token | new access token after reuse 401 unauthorized
odd input: __proto__, role=admin, {"$ne":null} as email, array password, q[]=a -> 400 validation_error; 150 kb body -> 413; malformed JSON -> 400
login timing, median of 6: known email wrong password 15 ms | unknown email 14 ms
set-cookie: (absent)   cache-control: (absent)   etag: W/"2b5-40EwuQZb+60tU9KwkAheQU2mbpk"   (on a token response)
login, 15 wrong passwords for one email: 401 x15, then the right password -> 200
DELETE /me, 8 wrong passwords: 403 password_incorrect x8, then the right password -> 204
register with an existing email: 409 email_taken
```
After the fixes (same probe on `fix/security-v1a`):
```
login, 15 wrong passwords: 401 401 401 401 401 401 401 401 401 401 429 429 429 429 429 ; right password after -> 429
DELETE /me: guess 1-5 403 password_incorrect, guess 6-8 429 rate_limited ; correct password after -> 429
cache-control  no-store   etag  (absent)   (token response and GET /me)
38 security events written to stderr, e.g. {"level":"security","at":"2026-12-06T15:53:18.503Z","event":"delete_blocked","requestId":"...","userId":"..."}
text search of those 38 lines for the test emails, passwords and "eyJ": 0 matches
```
The after-fix timing row is not comparable (the known account was already blocked, so it answered in 2 ms). Only the before-fix timing is evidence.

vitest, `apps/api`:
```
before: Test Files  6 passed (6)   Tests  109 passed | 4 skipped (113)
after:  Test Files  7 passed (7)   Tests  129 passed | 4 skipped (133)
```
Mutation check (each fix broken on purpose, `hardening.test.ts` must fail): remove `noStore` -> 2 failed; login counts nothing -> 6 failed; delete-me counts nothing -> 2 failed; event leaks the email -> 1 failed; login counts only after the database lookup -> 0 failed on the first run (the in-memory lookup answers instantly, so the test could not see the race), 1 failed after the test slowed the lookup. `tsc --noEmit` exit 0; `npm run lint` exit 0.

newman 6.2.3 against `src/server.ts` (`STORAGE=memory`, a fresh server per collection), 6 Dec 2026, after the fixes:
```
01-authentication       assertions 146, failed 0   (server wrote 8 events: 6 login_failed, 2 refresh_reuse_detected)
02-user-management      assertions 156, failed 0   (3 events)
04-ingredient-matching  assertions  82, failed 0   (0 events)
```
The counts equal the 22 Nov 2026 runs (146, 156, 82).

Dependencies and history:
```
npm audit --workspace apps/api: {'info': 0, 'low': 0, 'moderate': 0, 'high': 0, 'critical': 0, 'total': 0}
npm audit (whole repo): {'info': 0, 'low': 1, 'moderate': 6, 'high': 0, 'critical': 1, 'total': 8}
  critical: cross-spawn, "Command injection on Windows when spawning batch files" (via expo, eslint, shadcn: build tooling)
git history, all branches: .env files ever added: apps/api/.env.example only. Secret-pattern scan of added lines: 2 matches,
  both placeholders (one in apps/api/.env.example, one fake URI in a test file; no real credential)
apps/mobile and apps/web (main and feat/j12-pantry): no fetch, SecureStore, AsyncStorage or localStorage use yet
```

### 3.4 Evidence: independent re-run by the project's agents and the check script, 6 Dec 2026 (evening)

The owner asked for his agents to run the checks. The `code-checker` and `tester` agents (`.claude/agents/`) were started on `fix/security-v1a` with read-only instructions: report only, no edits, no commit, no push. Their reports, condensed (the tester says `git status` stayed empty):

```
code-checker:
  typecheck exit 0; web lint clean; mobile lint UNABLE (stub); CLAUDE.md hidden-character scan: no output
  10 routes: each is public on purpose with a zod schema, or behind requireAuth with a zod schema. None missing.
  .env: only apps/api/.env.example, placeholders only
  review note (see S12): "errors.ts:46 console.error logs the raw error on 5xx ... a driver error could echo connection details"
  not read line by line: http/failureThrottle.ts, http/noStore.ts
tester:
  API tests: 129 passed, 0 failed, 4 skipped (133)
  every response seen (200, 201, 400, 401, 404, 413, 429): Cache-Control: no-store and no ETag
  known email, 12 wrong passwords: 401 x10, then 429 x2 (Retry-After: 900); the correct password after that: 429
  clean re-run on fresh servers, unknown email: 401 x10, then 429 x2, same as a known email
  stderr after 18 events (login_failed 15, login_blocked 3): no email, password, "Bearer" or token in the log
  204,842-byte body to POST /auth/login: 413
  newman on a fresh server each: 01 146 passed 0 failed; 02 156 and 0; 04 82 and 0
```

The agents' numbers equal the 3.3 numbers.

`scripts/security-check.sh` (new, read-only) runs the CLAUDE.md pre-push steps 1 and 2, typecheck, lint, tests, `npm audit`, a search for public-key crypto and a Node post-quantum check, and prints one status word per line. It was tested against planted fakes in a throw-away repository before use: zero-width and right-to-left characters (both the `grep -P` and the `perl` path, which macOS needs), a fake key, token, private-key block and connection string, a real-looking and a plain-text-signature JWT. Everything planted was flagged, and a clean file and a placeholder connection string were not. The first version had two bugs the planted fakes exposed: a pattern starting with dashes was read by grep as an option, so it scanned for nothing; and the perl path printed wrong line numbers. Both were fixed. The JWT-shaped strings in the Postman collections (`docs/postman/01-authentication...json:914`, `02-user-management...json:232`) decode to a signature of the text `signed-with-a-wrong-secret-not-real`, so they are forged test fixtures; 0 of 10000 random 32-byte signatures were all printable text, which is how the script tells a fake from a real one.

```
bash scripts/security-check.sh, 6 Dec 2026, Node v22.23.5, OpenSSL 3.5.9
  fix/security-v1a (d1c3d85)        FAILED 0, UNABLE 1 (mobile lint stub), CONFIRM? 1 (npm audit whole repo: 8). tests 129 passed, 4 skipped
  fix/j07a (43932a6)                FAILED 0, UNABLE 1, CONFIRM? 1 (8). tests 109 passed, 4 skipped
  feat/j12-pantry (7d8bcda)         FAILED 0, UNABLE 1, CONFIRM? 1 (npm audit whole repo: 5)
  docs/database-first-plan (1d4851d) FAILED 0, UNABLE 1 (no node_modules in that worktree: typecheck and tests not run), CONFIRM? 1 (5)
```

### 3.5 Evidence: S12 fix, a second scanner and newman again, 6 Dec 2026 (late evening)

**S12 fix, commit `f02e062`.** Run in this session on `fix/security-v1a`:

```
npm run typecheck --workspace apps/api          exit 0
vitest src/__tests__/server-error-log.test.ts   Tests  7 passed (7)
vitest (whole API suite)                        Test Files  8 passed (8)   Tests  136 passed | 4 skipped (140)   (129 before, +7 new)
bash scripts/security-check.sh (before the stack-cut edit)  FAILED 0, UNABLE 1 (lint stub), CONFIRM? 1 (npm audit whole repo: 8)
```

Mutation checks (the fix was broken on purpose, the file restored and compared by SHA-256 each time):

```
old console.error(err) put back as the default sink    1 failed | 5 passed (6)
the message added back into the summary                3 failed | 3 passed (6)
the request id not passed to the logger                2 failed | 4 passed (6)
the stack cut after the message removed                1 failed | 6 passed (7)
```

**newman against a real server (fresh server per collection, `STORAGE=memory`):**

```
01-authentication       assertions 146, failed 0
02-user-management      assertions 156, failed 0   (default general rate limit)
04-ingredient-matching  assertions  82, failed 0   (default catalogue rate limit)
server_error lines in the server logs: none (no 5xx happened)
```

First attempt with the limits raised to 100000: 02 and 04 each had one failure, "rate limit reached within N requests". That was my setup (the test needs the limiter to fire), not the API. Re-run with default limits: 0 failed.

**semgrep 1.188.0** (the owner's fork `semgrep` is identical to upstream; rules from the `semgrep-rules` repository cloned from git, internet and telemetry off), rule sets `javascript` and `typescript`, on `apps` and `packages` of `fix/security-v1a` at `4ec8eab`. A planted file was scanned first: 6 findings (reflected XSS, `eval` of input, hardcoded JWT secret and others); it did **not** flag a planted command-injection line, so semgrep is a second opinion here, not proof.

```
113 files scanned, 37 findings, 1 parse error
apps/api/src outside __tests__: 0 findings
apps/api tests: 7 (one WARNING: security-matrix.test.ts:60 unsafe-dynamic-method, `request(app)[route.method]` with a fixed list of methods)
apps/mobile 23, apps/web 7: INFO style notes (react-props-spreading, jsx-not-internationalized, missing-template-string-indicator)
parse error: packages/catalogue-search/src/index.ts:4  `export type * from './types'` (newer syntax), so that file is only partly scanned
```

**Not run:** `gitleaks`, `osv-scanner`, `grype`, `nuclei` (UNABLE: this machine cannot download the programs, their Go libraries or their vulnerability databases), `zizmor` and `checkov` (nothing to scan: no `.github/workflows`, no Dockerfile or Terraform). Details in `docs/SKILLS_MAP.md` on branch `feat/agent-skills`.

## 4. Postman test matrix
Ten collections, each protected endpoint run through the twelve cases below. Fill the table with PASS, FAIL or NOT RUN and the evidence (request name and the response line).

Collections: 1 Authentication · 2 User management · 3 Pantry · 4 Ingredient matching · 5 Recipes · 6 Meal planner · 7 Shopping list · 8 Food chat · 9 Subscriptions · 10 Admin.

Cases for every protected endpoint:
1. Valid authentication
2. Missing authentication
3. Expired authentication
4. Invalid authentication
5. Unauthorized user (wrong role)
6. Another user's record
7. Invalid request body
8. Missing required fields
9. Invalid data types
10. Unexpected extra parameters
11. Rate-limit behaviour
12. Correct error response (no stack traces, no database details)

| Collection | Endpoints | Cases run | PASS | FAIL | Evidence |
|---|---|---|---|---|---|
| 1 Authentication | register, login, refresh, logout | 1, 2, 4, 7, 8, 9, 10, 11, 12 (case 3 in vitest only: needs clock control; 5 not applicable, no roles) | 146 assertions | 0 | newman 22 Nov 2026, see 3.2 |
| 2 User management | GET /me, PATCH /me/preferences, DELETE /me | 1, 2, 4, 6, 7, 8, 9, 10, 11, 12 (case 3 in vitest only; 5 not applicable) | 156 assertions | 0 | newman 22 Nov 2026, see 3.2. All 12 cases also in vitest `security-matrix.test.ts` |
| 3 Pantry | — | 0 | — | — | NOT RUN |
| 4 Ingredient matching | GET /catalogue/search, GET /catalogue/:id/substitutes (public) | 7, 9, 10, 11, 12 (auth cases do not apply to public routes) | 82 assertions | 0 | newman 22 Nov 2026, see 3.2 |
| 5 Recipes | — | 0 | — | — | NOT RUN |
| 6 Meal planner | — | 0 | — | — | NOT RUN |
| 7 Shopping list | — | 0 | — | — | NOT RUN |
| 8 Food chat | — | 0 | — | — | NOT RUN |
| 9 Subscriptions | — | 0 | — | — | NOT RUN |
| 10 Admin | — | 0 | — | — | NOT RUN |

## 5. Findings log
| ID | Severity | What | Where | Fixed | Re-tested |
|---|---|---|---|---|---|
| S1 | Medium (before any deployment) | No `trust proxy` setting. Behind a hosting proxy every user would share the proxy's IP, so one busy user could rate-limit everyone. Set `app.set('trust proxy', <exact hop count>)` for the chosen host; never `true`. Spoofed `X-Forwarded-For` is ignored today (probe 3.1). | `apps/api/src/app.ts` | No | No |
| S2 | Low | The 429 response is plain text, not the API's JSON error format. Clients that parse JSON errors will fail on it. Fix: give `rateLimit` a `handler` that sends `{ error: { code: 'rate_limited', ... } }`. | `apps/api/src/app.ts` | Yes, 22 Nov 2026 (`apps/api/src/http/rateLimit.ts`) | Yes, 22 Nov 2026: `app.test.ts` `applies the rate limit` expects `{ error: { code: 'rate_limited', message: 'Too many requests, try again later' } }`; newman `Pass  429 uses the JSON error shape` |
| S4 | Low | `POST /auth/register` answers 409 `email_taken` for an existing email, so a caller can learn that an email has an account. Login does not leak this. Fix needs email verification (register always answers the same, the email says what happened). Slowed by the auth rate limit. | `apps/api/src/routes/auth.ts` | No | No |
| S5 | Medium (before running more than one instance) | Rate-limit counters live in process memory. With several API instances each counts separately, so the real limit is multiplied. Use a shared store (for example MongoDB or Redis) before scaling out. | `apps/api/src/http/rateLimit.ts` | No | No |
| S3 | Low (build tooling, not shipped to users) | `npm audit`, 22 Nov 2026: "3 moderate severity vulnerabilities", minimatch 7.0.0 - 11.0.0 (GHSA-g3hv-75wg-m249) through `@expo/fingerprint` in `expo`. The offered fix ("Will install expo@52.0.49, which is a breaking change") would downgrade Expo. Do not apply; wait for an Expo patch. | `apps/mobile` dependencies | No | No |
| S6 | Low | Token and profile responses had no `Cache-Control`, and carried ETags. A shared device or proxy could keep them. | `apps/api/src/app.ts` | Yes, 6 Dec 2026 (`http/noStore.ts`, commit 3583f3f on `fix/security-v1a`) | Yes, 6 Dec 2026 (3.3, `hardening.test.ts`) |
| S7 | Medium | No per-account limit on login: 15 wrong passwords in a row were all answered, then the right one worked. Many IPs together could guess one account's password at the per-IP rate each. Trade-off kept on purpose: anyone who knows an email can block that account's logins for 15 minutes. | `apps/api/src/routes/auth.ts` | Yes, 6 Dec 2026 (10 attempts per email per 15 min) | Yes, 6 Dec 2026 (3.3) |
| S8 | Low | `DELETE /me` allowed unlimited wrong-password guesses per user (a stolen access token could be used to guess the password). | `apps/api/src/routes/me.ts` | Yes, 6 Dec 2026 (5 per user per 15 min) | Yes, 6 Dec 2026 (3.3) |
| S9 | Medium | No trace of failed logins, refresh-token reuse or account deletion. | `apps/api/src/routes` | PARTLY, 6 Dec 2026: JSON lines on stderr only. A stored audit log needs a collection (an Atlas write, owner's yes) | Events: yes (3.3) |
| S10 | Low (build tooling) | `npm audit` 6 Dec 2026: 8 vulnerabilities (1 low, 6 moderate, 1 critical), all in `expo`, `eslint`, `shadcn` trees; 0 in `apps/api`. The critical one (cross-spawn) is described as a Windows problem. `npm audit fix --dry-run` says a fix is available. Not applied: it changes the Expo tree and the phone build cannot be tested here. | root `package-lock.json` | No | No |
| S11 | Medium (before deployment) | Hosting and the Atlas network list pull in different directions. Render page copy dated 5 Dec 2026: 'Your service might use *any* IP address within its associated ranges'; ranges are shared by all services in a region; static addresses only with dedicated IPs. Atlas free-cluster page copy dated 5 Dec 2026: no private endpoints, no network peering, no database auditing, minimum TLS version cannot be set, backups only as a private preview. So an Atlas allow-list that names only the API's IP cannot be kept on Render's free instance, and an allow-everyone entry would leave strong credentials as the only gate. Owner decision, see `docs/SECURITY_PLAN_V1.md`. | Atlas network access, host choice (D14) | No | No |
| S12 | Low | The 5xx error handler logs the whole error object with `console.error(err)`: message and stack. Library errors can carry values (a MongoDB duplicate-key message names the key value). Clients never see it; the response body is generic. The email duplicate-key is already turned into a 409 (`storage/mongo.ts:58`), so the known path does not leak. Other paths are UNVERIFIED because the Mongo code has never run against a database (UNABLE, section 6). Found by the code-checker agent, 6 Dec 2026. Fix made 6 Dec 2026 (late evening) after the owner said "yes continue with what you needed permission on" (read as covering this item; it is one local commit and easy to revert): the default 5xx log is now one JSON line with the error name, its code, the request id and up to 8 stack frames, and no message. The stack is cut after the message first, because a message with a line break could otherwise pass user text as a "frame" (found while reading the first version of the fix). `logError` still gets the original error and now also `{ requestId }`. Evidence in 3.5. Not merged. Debugging cost: a 5xx now needs the request id and the stack frames to find the cause; the message is gone from the log. | `apps/api/src/errors.ts` (`describeServerError`) | Yes, commit `f02e062` on `fix/security-v1a`, not pushed | Yes, see 3.5 |

## 6. What was NOT checked
(the audit must list this at the end)
- Authentication with a real database: the J07a routes were tested only with in-memory storage (3.2). The MongoDB repositories (`apps/api/src/storage/mongo.ts`) are UNVERIFIED: the `mongodb-memory-server` binary download was refused (fastdl.mongodb.org, HTTP 403) in the build session, 22 Nov 2026.
- Account recovery, roles, audit log: not built.
- Postman app: collections 1, 2 and 4 (`docs/postman/`) were run with newman only, not in the Postman app or workspace.
- MongoDB connection with `nutritale_app`: the API can now connect (`STORAGE=mongo`), but it was not run against Atlas.
- HTTPS and production settings: nothing is deployed.
- 6 Dec 2026, UNABLE: the MongoDB repositories against a real database. Docker is installed here but its daemon is not running (`failed to connect to the docker API at unix:///var/run/docker.sock`), and `curl -sI https://fastdl.mongodb.org/` answered `HTTP/1.1 403 Forbidden (agent proxy: no rule or network setting allows this host)`.
- 6 Dec 2026, not checked: the host's own HTTP settings (request timeouts, HTTP/2, TLS version, HSTS from the host), the real `TRUST_PROXY` hop count, behaviour with more than one API instance, the mobile and web apps talking to the API (they do not yet). Collections 1, 2 and 4 were re-run with newman only (3.3), not in the Postman app.
- 6 Dec 2026 (evening), not checked: the agents and the script ran against in-memory storage only and on one machine (Linux, Node v22.23.5). The script has not been run on the owner's MacBook; its `perl` path was tested here by forcing it, not on macOS. The code-checker did not read `http/failureThrottle.ts` and `http/noStore.ts` line by line (it said so); those two files are covered by `hardening.test.ts` and the mutation checks in 3.3.
