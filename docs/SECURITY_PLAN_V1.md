# SECURITY_PLAN_V1.md: security for V1 (API, database, apps)

**Status: DRAFT for the owner's approval.** Written 6 Dec 2026 after a defensive review of the V1 API. AI tools were used and this file says so on purpose. This plan is about protecting NutriTale. It contains no attack tools and no instructions for attacking anyone else.

**Owner request (6 Dec 2026, voice call):** make the security tight, starting with V1. The goal is that the endpoints cannot be abused. The way to get there is a login or a check on every endpoint, validation on every input and a limit on every guessable thing, not hiding the endpoints.

Labels: **DONE** = built and tested on a local branch, not pushed. **Checked** = ran in the review session and the output is quoted in `SECURITY_AUDIT.md` section 3.3 (on branch `fix/security-v1a`). **UNABLE** = could not be run here. **UNKNOWN** = not found. **UNVERIFIED** = from memory or a third-party page. **NEEDS YOUR YES** = money, keys, deploy, Atlas writes or pushing. **CONFIRM?** = a choice for the owner.

---

## 1. Where V1 stands (Checked, 6 Dec 2026)

Code reviewed: the whole `apps/api/src` on branch `fix/j07a` (the J07 accounts, user and catalogue routes). A probe sent real HTTP requests to the API running with in-memory storage.

| Control | Result |
|---|---|
| Unknown paths and methods (22 paths x 8 methods, including `/admin`, `/.env`, `/.git/config`) | PASS: every one answers the same 404 JSON. Nothing to find by guessing. |
| Missing, wrong, forged or `alg: none` tokens on `/me` | PASS: identical 401 body each time (69 bytes). |
| Refresh-token reuse | PASS: the whole session family dies, including the new access token. |
| Odd input: `role=admin`, `__proto__`, `{"$ne":null}` as an email, array as a password, array query | PASS: 400 `validation_error`. Strict schemas reject unknown fields. |
| Oversized body, malformed JSON | PASS: 413 and 400, one error shape, no stack trace. |
| CORS | PASS: only the listed origins get the header. |
| Login timing, unknown email vs wrong password | PASS: 14 ms vs 15 ms (median of 6). |
| Passwords | PASS by code review: Argon2id, 19 MiB, 2 iterations, length 10 to 128. |
| Database queries | PASS by code review: filters are built only from validated strings, so operator injection cannot reach the driver. NOT run against a database (see G4). |
| Dependencies of the API | `npm audit --workspace apps/api`: 0 vulnerabilities. Whole repo: 8 (1 critical, in build tooling, see G12). |
| Secrets in git history, all branches | 2 pattern matches, both placeholders. No `.env` ever committed except `.env.example`. A pattern scan is not proof; see G3. |
| Atlas, read-only look on 6 Dec 2026 | One database user for the app with `readWrite` on one database only; a separate admin user; free cluster in Cape Town; the network access list has one single-address entry and nothing open to everyone. |

## 2. Fixed on branch `fix/security-v1a` (DONE, not pushed)

Three commits on top of `fix/j07a` (`3583f3f`, `b020035`, `d1c3d85`). Tests: 129 passed, 4 skipped (was 109). Each fix was broken on purpose to prove its test fails without it. The Postman collections 1, 2 and 4 pass through the real server (146, 156 and 82 assertions, 0 failed).

1. **S6 no-store.** Every response says `Cache-Control: no-store`; ETags are off. Token and profile responses can no longer be kept by a browser, proxy or CDN.
2. **S7 per-account login limit.** 10 attempts per email per 15 minutes, on top of the per-IP limit. Before: 15 wrong passwords in a row, then the right one worked. After: 10 answers, then 429 even for the right password, until the window ends. Parallel guesses are counted too. Unknown emails are counted the same way, so the 429 does not reveal whether an account exists. **CONFIRM?** The price: someone who knows your email can block your login for up to 15 minutes. The numbers are two constants in `apps/api/src/http/failureThrottle.ts` (`DEFAULT_LOGIN_THROTTLE`).
3. **S8 delete-account guesses.** 5 wrong passwords per user per 15 minutes on `DELETE /me`.
4. **S9 security events (partly).** One JSON line on stderr for: failed login, blocked login, refresh-token reuse, wrong password on delete, blocked delete, account deleted. Each carries a request id and an internal user id, or for login a keyed hash of the email. Never the email, a password, a token or an IP address. Not stored anywhere yet (G8).

## 3. Open gaps, highest risk first

| ID | Gap | Why it matters | Fix | Needs | Status |
|---|---|---|---|---|---|
| G1 | **Atlas network access vs hosting (S11).** | Today only one address can reach Atlas. A hosted API will not have that address. Render's own page (copy retrieved 5 Dec 2026): "Your service might use *any* IP address within its associated ranges", ranges are shared by all services in a region, static addresses only with dedicated IPs. Atlas free clusters (page copy 5 Dec 2026): no private endpoints, no network peering. | Choose one, see section 4. | NEEDS YOUR YES (Atlas change, possible spend) | CONFIRM? |
| G2 | **Free Atlas has weak safety nets** (page copy 5 Dec 2026): no database auditing, minimum TLS version cannot be set, backups only as a private preview, 0.5 GB, 500 connections, 100 operations per second. | If data is lost or tampered with, there is no log and probably no backup. | Own export of the data on a schedule once real users exist; keep real user data small; upgrade the cluster before paying students depend on it. | Spend decision later | WAITING |
| G3 | **Secrets and accounts.** Public repo, many keys coming (Atlas password, `JWT_SECRET`, NutriGraph, data.gov, payment keys). | One leaked key can end the project. | Owner to-dos 1 to 5 in section 6. | NEEDS YOUR YES (touching keys and settings) | WAITING |
| G4 | **The MongoDB code has never run against a database** (`storage/mongo.ts`). | A bug there is a data bug or a security bug. | Run the repositories against a throw-away local `mongod` first (the MacBook, Docker or a local install). Today: UNABLE, the Docker daemon is not running here and the proxy refuses the MongoDB download host (HTTP 403). Add `$jsonSchema` validators as code in the same step. The app user has `readWrite`; whether it may create a collection with a validator or change one later: UNVERIFIED. | Local only until the first Atlas write, which NEEDS YOUR YES | UNABLE |
| G5 | **Register says whether an email exists (S4).** | Anyone can test whether a person has an account. | Email verification: register always answers the same and the email says what happened. Needs an email service (none chosen, free tier UNKNOWN). | Owner decision on email service | CONFIRM? |
| G6 | **No account recovery.** | A user who forgets the password is locked out for good; support will be tempted to do it by hand. | Reset link: single use, expires, built from a fixed configured base URL, never from the request's Host header (an audit row already says this). Same email service as G5. | As G5 | WAITING |
| G7 | **Real `TRUST_PROXY` hop count (S1).** | Wrong number = every user shares one limit, or a spoofed `X-Forwarded-For` dodges it. | After the first deploy: read the host's proxy count, set it, then send one request with a fake `X-Forwarded-For` and confirm the limiter still keys on the real address. | A host | UNKNOWN |
| G8 | **No stored audit log.** | Events on stderr vanish with the host's log retention (UNKNOWN). | A `security_events` collection with an expiry index (for example 90 days; the number is a choice). Needs an Atlas write. | NEEDS YOUR YES | WAITING |
| G9 | **Counters live in one process (S5).** | Fine for one instance; with two, every limit doubles. | Move counters to a shared store before running more than one instance. | Only when scaling | WAITING |
| G10 | **HTTPS and host settings.** | HSTS and TLS come from the host. Request time-outs are Node's defaults. | After the first deploy: check HTTPS-only redirect, HSTS, TLS version and time-outs with the host's settings page and `curl -sI`. Certificates: section 9. | A host | UNKNOWN |
| G11 | **Clients are not wired to the API yet** (no `fetch`, `SecureStore`, `AsyncStorage` or `localStorage` use in `apps/mobile` or `apps/web`, Checked). | The mistakes happen when they are. | Client rules, section 5. | The J-job that connects them | WAITING |
| G12 | **Dependencies (S10).** `npm audit`: 8 in the whole repo, the critical one (cross-spawn) is described as a Windows problem, all in `expo`, `eslint`, `shadcn` trees. `npm audit fix --dry-run` says fixes exist. | Build tooling, not shipped to users. | Apply `npm audit fix` on a branch and test the phone build on the owner's phone. It touches the Expo tree, so it was not applied. Turn on GitHub's dependency alerts (owner to-do 3). | NEEDS YOUR YES (phone test) | CONFIRM? |
| G13 | **No automatic checks on push.** `main` has no CI workflow, no `SECURITY.md`, no dependency bot. | The push checklist in `CLAUDE.md` depends on a person remembering. | A workflow that runs typecheck, tests, lint, `npm audit` and the hidden-character scan, with its actions pinned to full commit hashes. I did not write the file: the current action versions and hashes are UNKNOWN from here. | Pushing | WAITING |
| G14 | **Personal data and the law.** The API stores email, first name, market, locale, allergens and diets. Allergens and diets may count as health information. | South African privacy law (POPIA) has stricter rules for health information. As far as I know, section 26; UNVERIFIED. I am not a lawyer. | Read the Act or ask the Information Regulator before real users. Needed anyway: a privacy policy page, and `DELETE /me` must wipe every new collection that holds user data (a test per collection). | Owner | UNKNOWN |

## 4. G1: three ways to let a hosted API reach Atlas (CONFIRM?)

I have not picked one for you. Nothing here is changed in Atlas.

| Option | What it means | Cost | Risk |
|---|---|---|---|
| A. Open the Atlas list to everyone (0.0.0.0/0) | The API on Render's free instance can connect from any address. | Free | The database password becomes the only gate. Needs a long random password for `nutritale_app`, TLS only, and no other user with broad rights besides the admin one that the app never uses. The audit's own checklist row says "no allow-everyone entry", so this breaks that rule on purpose. |
| B. Dedicated outbound IP on the host | One fixed address; Atlas lists only that. Render's page says dedicated outbound IPs can be added to a workspace. | Price and plan UNKNOWN | Safest of the three. Spending: NEEDS YOUR YES. |
| C. Allow Render's published ranges for the region | Atlas lists the ranges, not everyone. | Free | The ranges are shared by every Render customer in the region and can change. Read the page for the real list: UNKNOWN. |

My reading: while there are no real users, none of A to C is urgent. Decide before the first deploy that touches Atlas. If the choice is "free only", A with the controls above is the only free route I found. That is an opinion, not a finding.

## 5. Rules for new routes and for the apps

**Every new route (V1: pantry, recipes, shopping list):**
1. Authentication on the route unless it is public on purpose (the catalogue is).
2. The user id comes from the token, never from the body, query or path. Every database query filters by it.
3. A strict zod schema for body, query and params. Unknown fields rejected.
4. Run the twelve cases from `SECURITY_AUDIT.md` section 4 and add the route to `security-matrix.test.ts`.
5. Anything guessable or expensive gets its own limit (per user, not only per IP).
6. Photo uploads (decision D11, OPEN) are the highest-risk route type: limit size and type, never serve uploads from a public folder, and give them their own review.
7. `DELETE /me` removes the new data, with a test.

**Phone app (before it talks to the API):**
1. Tokens in `expo-secure-store`, never `AsyncStorage`, never logged.
2. HTTPS only. No secret in the app: anything named `EXPO_PUBLIC_` is readable by anyone who unpacks the app.
3. **Refresh one request at a time.** If two requests hit an expired token together and both refresh, the second looks like token reuse and the API kills the session on purpose. The app needs a single shared "refresh in progress" step.

**Web app:** decide where the token lives (memory or an HttpOnly cookie) when sign-in is built. `next.config.ts` sets no security headers today; add the simple ones first, a Content-Security-Policy later because it can break the page.

## 6. Owner to-dos (numbered)

1. **NEEDS YOUR YES.** Push `fix/security-v1a` yourself after reading `git diff --staged` for each commit (CLAUDE.md steps 1 to 5). Also push `fix/j07a` first, because the security branch is built on it.
2. **CONFIRM?** The login limit (10 per 15 minutes) and the delete limit (5 per 15 minutes): keep or change.
3. **NEEDS YOUR YES.** On GitHub, in the repository settings: turn on secret scanning with push protection, dependency alerts, private vulnerability reporting, and a rule that `main` needs a pull request. UNVERIFIED: the menu names, GitHub moves them. Turn on two-step sign-in for GitHub, Atlas and the host.
4. **NEEDS YOUR YES.** Decide G1 (A, B or C) before the first deploy.
5. **NEEDS YOUR YES.** When the real `nutritale_app` password and `JWT_SECRET` are made: generate them with the command in `.env.example`, keep them in the host's secret settings and a password manager, never in chat or git. If one was ever pasted anywhere public, rotate it (`CLAUDE.md` step 2).
6. **CONFIRM?** Email service for verification and reset (G5, G6).
7. **NEEDS YOUR YES.** Try `npm audit fix` on a branch and test the phone build (G12).
8. Ask a person who knows POPIA about allergen and diet data before real users (G14).

## 7. If a secret leaks (copy this before you need it)

1. Do not delete the message or the commit first. Rotate first.
2. Rotate in this order: the `nutritale_app` password in Atlas (then update the host), `JWT_SECRET` (this signs everyone out, which is fine), then any API key (NutriGraph, data.gov, payment).
3. If it was committed, treat it as leaked even after removal. Clean the history only after rotating.
4. Write what happened and when in `SECURITY_AUDIT.md` section 5.

## 8. Not checked

- The MongoDB repositories against a database (UNABLE, G4).
- The host: HTTPS, HSTS, TLS version, time-outs, proxy count (nothing is deployed).
- More than one API instance.
- The mobile and web apps against the API (not connected yet).
- Any payment route (decision D13 covers payments; no payment route exists in the API yet).
- The legacy NutriTale app and the Cortex Synapse app (Supabase and Lovable need Tony's accounts and are out of scope here).
- A professional penetration test. This was a review and a local probe, not one.

## 9. Hosting checklist: certificates (run it every time we choose or move a host)

**Why this is here.** The owner sent a reel about website security certificates (the padlock behind HTTPS) and asked that it be used every time NutriTale is hosted or moved. What the reel says, as read from his screenshots in an earlier session: Chrome will block older P-256 certificate keys on 15 March 2027, new quantum-proof certificates follow later in 2027, and on managed hosting the certificate is "managed automatically".

**What is and is not confirmed (6 Dec 2026).** The review session hit its usage limit before the sources could be read, so nothing below is confirmed from a page.
- UNVERIFIED: the reel's P-256 date (15 March 2027) and "later in 2027". I did not find them stated in a page I read.
- UNVERIFIED, from memory: the CA/Browser Forum ballot SC-081v3 ("Introduce Schedule of Reducing Validity and Data Reuse Periods") cuts the longest allowed life of a TLS certificate in steps: 200 days from 15 March 2026, 100 days from 15 March 2027, 47 days from 2029. Search results show the ballot exists and that vendors write about "6-month" and "47-day" certificates; I did not read the numbers on the page.
- Search results show Google published a plan for quantum-safe HTTPS certificates in Chrome (Google security blog, 27 Feb 2026, "Cultivating a robust and efficient quantum-safe HTTPS"). Its contents: UNVERIFIED.
- **To do before the first deploy:** read those two pages (`cabforum.org`, ballot SC-081v3; the Google post above) and replace this block with what they say. Dates move.

**What does not depend on the dates.** Certificate lifetimes are getting shorter, so a certificate installed by hand will expire unnoticed. NutriTale must never rely on one.

**The checklist (every host choice or move):**
1. The host issues and renews the certificate by itself. Read the host's own page and write down how (name of the feature, who renews, how many days before expiry). Not found = do not use that host for the API.
2. No certificate or private key in git, in the app, or in chat.
3. After a custom domain is pointed at the host, open it and confirm the padlock and the certificate's end date. Do it again after a month.
4. Ask or read which key type the host's certificate uses (ECDSA P-256, other ECDSA, or RSA) and whether the host says it covers the 2027 changes. UNKNOWN until read; write the answer in `SECURITY_AUDIT.md`.
5. Set an alert that warns before a certificate expires (any monitor that checks the end date; none chosen, free option UNKNOWN).
6. HTTP goes to HTTPS, HSTS is on, and `curl -sI` against the real address shows both (also section 3, G10).
7. The phone app does not pin certificates in V1. Pinning breaks every time a certificate rotates, and rotation is about to get more frequent.
8. Record the date of the check and the host's answers in `SECURITY_AUDIT.md`, and re-read the two sources if more than a few months have passed.

**CONFIRM? (`CLAUDE.md` is the owner's file, so this is a proposal, not a rule):** add one line to its working rules: "Before choosing or moving a host, or deploying, run the certificate checklist in `docs/SECURITY_PLAN_V1.md` section 9 and ask the owner before the deploy."

