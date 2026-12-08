# SECURITY_PLAN_V1.md: security for V1 (API, database, apps)

**Status: DRAFT for the owner's approval.** Written 6 Dec 2026 after a defensive review of the V1 API; sections 9 and 10 were checked against sources the same evening. AI tools were used and this file says so on purpose. This plan is about protecting NutriTale. It contains no attack tools and no instructions for attacking anyone else.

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

Six commits on top of `fix/j07a` (`3583f3f`, `b020035`, `d1c3d85`, `4ec8eab` which adds `scripts/security-check.sh` and records the agents' independent re-run in `SECURITY_AUDIT.md` section 3.4, `f02e062` which is the S12 fix, and `a59a9f2` which records it in section 3.5). Tests: 136 passed, 4 skipped (was 109; re-run 7 Dec 2026). Each fix was broken on purpose to prove its test fails without it. The Postman collections 1, 2 and 4 pass through the real server (146, 156 and 82 assertions, 0 failed).

1. **S6 no-store.** Every response says `Cache-Control: no-store`; ETags are off. Token and profile responses can no longer be kept by a browser, proxy or CDN.
2. **S7 per-account login limit.** 10 attempts per email per 15 minutes, on top of the per-IP limit. Before: 15 wrong passwords in a row, then the right one worked. After: 10 answers, then 429 even for the right password, until the window ends. Parallel guesses are counted too. Unknown emails are counted the same way, so the 429 does not reveal whether an account exists. **CONFIRM?** The price: someone who knows your email can block your login for up to 15 minutes. The numbers are two constants in `apps/api/src/http/failureThrottle.ts` (`DEFAULT_LOGIN_THROTTLE`).
3. **S8 delete-account guesses.** 5 wrong passwords per user per 15 minutes on `DELETE /me`.
4. **S9 security events (partly).** One JSON line on stderr for: failed login, blocked login, refresh-token reuse, wrong password on delete, blocked delete, account deleted. Each carries a request id and an internal user id, or for login a keyed hash of the email. Never the email, a password, a token or an IP address. Not stored anywhere yet (G8).
5. **S12 server-error log (G15).** The 5xx handler now logs one JSON line with the event name, request id, error name, error code (cut to 64 characters) and at most 8 stack frames. It no longer logs the message line, which library errors can fill with user values. 7 new tests, including one for a multi-line message that tried to pass user text off as stack frames. Evidence: `SECURITY_AUDIT.md` section 3.5.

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
| G10 | **HTTPS and host settings.** | HSTS and TLS come from the host. Request time-outs are Node's defaults. | After the first deploy: check HTTPS-only redirect, HSTS, TLS version and time-outs with the host's settings page and `curl -sI`. Certificates and post-quantum settings: sections 9 and 10. | A host | UNKNOWN |
| G11 | **Clients are not wired to the API yet** (no `fetch`, `SecureStore`, `AsyncStorage` or `localStorage` use in `apps/mobile` or `apps/web`, Checked). | The mistakes happen when they are. | Client rules, section 5. | The J-job that connects them | WAITING |
| G12 | **Dependencies (S10).** `npm audit`: 8 in the whole repo, the critical one (cross-spawn) is described as a Windows problem, all in `expo`, `eslint`, `shadcn` trees. `npm audit fix --dry-run` says fixes exist. | Build tooling, not shipped to users. | Apply `npm audit fix` on a branch and test the phone build on the owner's phone. It touches the Expo tree, so it was not applied. Turn on GitHub's dependency alerts (owner to-do 3). | NEEDS YOUR YES (phone test) | CONFIRM? |
| G13 | **No automatic checks on push.** `main` has no CI workflow, no `SECURITY.md`, no dependency bot. | The push checklist in `CLAUDE.md` depends on a person remembering. | A workflow that runs typecheck, tests, lint, `npm audit` and the hidden-character scan, with its actions pinned to full commit hashes. I did not write the file: the current action versions and hashes are UNKNOWN from here. Until then, `bash scripts/security-check.sh` (on `fix/security-v1a`) runs the push checks by hand and prints DONE, FAILED or UNABLE per line. | Pushing | WAITING |
| G14 | **Personal data and the law.** The API stores email, first name, market, locale, allergens and diets. Allergens and diets may count as health information. | South African privacy law (POPIA) has stricter rules for health information. As far as I know, section 26; UNVERIFIED. I am not a lawyer. | Read the Act or ask the Information Regulator before real users. Needed anyway: a privacy policy page, and `DELETE /me` must wipe every new collection that holds user data (a test per collection). | Owner | UNKNOWN |
| G15 | **The 5xx error handler logs the whole error object (S12).** | Library errors can carry values, for example a MongoDB duplicate-key message names the key value. Clients never see it; only the host's log does. The known email duplicate-key is already a 409. Found by the `code-checker` agent, 6 Dec 2026. | Done on `fix/security-v1a`, commit `f02e062`, after your "yes continue" of 6 Dec: the log now has the error name, code, request id and stack frames, not the message line. 7 new tests, mutation-checked; evidence in `SECURITY_AUDIT.md` 3.5. It is one commit: revert it if you want the message back, at the cost of the leak risk. Not pushed, not merged. | Owner (push and merge) | DONE (local), NEEDS YOUR YES to push |

## 4. G1: ways to let a hosted API reach Atlas (CONFIRM?)

**In plain words.** Atlas only answers computers whose address is on its allow-list. Today the list has one address. When the API runs on a server, that server's address must be on the list, or the API cannot reach the database. G1 is the choice of how to do that safely. Facts below were read on 8 Dec 2026 from stored copies of the pages (a copy can be days old); prices are in the currency the page used.

I have not picked one for you. Nothing here is changed in Atlas.

| Option | What it means | Cost | Risk |
|---|---|---|---|
| A. Open the Atlas list to everyone (0.0.0.0/0) | The API on Render's free instance can connect from any address. | Free | The database password becomes the only gate. MongoDB's own blog says 0.0.0.0/0 "represents the single most dangerous configuration in database security" (stored copy dated 21 Nov 2026). Needs a long random password for `nutritale_app`, TLS only, and no other user with broad rights besides the admin one that the app never uses. The audit's own checklist row says "no allow-everyone entry", so this breaks that rule on purpose. |
| B. Dedicated outbound IP on Render | One fixed address; Atlas lists only that. | Render's docs: needs a Pro workspace plan or higher, and each IP set (3 addresses) is billed monthly. Render's pricing page: Pro is "$25/mo" plus compute, dedicated IPs are "$100 per month for each IP set". So about $125 a month before any compute. Rand not checked. | Safest on Render, and far above the R230 a month in your own hosting plan. Spending: NEEDS YOUR YES. |
| C. Allow Render's published ranges for the region | Atlas lists the ranges, not everyone. | Free | The ranges are shared by every Render customer in the region and can change. Read the page for the real list: UNKNOWN. |
| D. Run the API on your own Hetzner server (your plan) and allow that server's one address | A rented server has its own fixed address. Atlas lists only that. Atlas allows up to 200 entries (Atlas docs). | The server you already planned: Hetzner CX33 is €8.49 a month excluding VAT and excluding IPv4 (Hetzner price page, from 15 Jun 2026); a trade article adds €0.50 for IPv4, so €8.99. At €1 = R18.59 (a copy dated 27 Oct 2026, not today's rate) that is about R167, inside the R230 budget. | Two checks before relying on it. (1) Availability: Hetzner's own page copy says the CX33 is "currently unavailable", and the trade article (checked 20 Oct 2026) says all Cost-Optimized plans showed a disabled Create button; UNKNOWN today. (2) Distance: those plans exist only in Nuremberg, Falkenstein and Helsinki, and your Atlas cluster is in Cape Town, so every database call crosses continents; delay not measured here. Also you run the server's own security: firewall, updates, SSH keys. |
| E. Put MongoDB on the same server and drop Atlas | Nothing outside reaches the database, so there is no allow-list to widen. | No Atlas; same server | You do backups and updates yourself. The server's 8 GB RAM would be shared with the app and the AI model (your hosting plan). Bigger change; not researched further. |

My reading (an opinion, not a finding): none of this is urgent while there are no real users; decide before the first deploy that touches Atlas. A needs the most care and MongoDB itself warns against it. B costs many times your budget. If the app stays on Atlas, D fits your own plan and costs nothing extra, once the server type and the distance are checked. E removes the question but is a bigger decision.

Sources for this section (stored copies read 7 to 8 Dec 2026): render.com/docs/dedicated-ips; render.com/pricing; docs.hetzner.com/general/infrastructure-and-availability/price-adjustment/; hetzner.com/cloud/cost-optimized; bitdoze.com/hetzner-cloud-cost-optimized-plans/ (a trade site, checked 20 Oct 2026); mongodb.com/company/blog/innovation/stop-a-dangerous-database-security-mistake-wildcard-ips; mongodb.com/docs/atlas/security/ip-access-list/; wise.com/gb/currency-converter/eur-to-zar-rate (copy dated 27 Oct 2026). The Atlas pages do not mention free (M0) clusters, so whether the free cluster has any extra limit on the allow-list is UNKNOWN.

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

1. **NEEDS YOUR YES.** Push `fix/security-v1a` yourself. Before each push run `bash scripts/security-check.sh` (it is on `fix/security-v1a`; copy it to the other branches or run it from there) and read `git diff --staged` for each commit (CLAUDE.md steps 1 to 5). Also push `fix/j07a` first, because the security branch is built on it. On 6 Dec 2026 the script found no FAILED line on any of the four local branches (`SECURITY_AUDIT.md` section 3.4).
2. **CONFIRM?** The login limit (10 per 15 minutes) and the delete limit (5 per 15 minutes): keep or change.
3. **NEEDS YOUR YES.** On GitHub, in the repository settings: turn on secret scanning with push protection, dependency alerts, private vulnerability reporting, and a rule that `main` needs a pull request. UNVERIFIED: the menu names, GitHub moves them. Turn on two-step sign-in for GitHub, Atlas and the host.
4. **NEEDS YOUR YES.** Decide G1 (A, B, C, D or E in section 4) before the first deploy.
5. **NEEDS YOUR YES.** When the real `nutritale_app` password and `JWT_SECRET` are made: generate them with the command in `.env.example`, keep them in the host's secret settings and a password manager, never in chat or git. If one was ever pasted anywhere public, rotate it (`CLAUDE.md` step 2).
6. **CONFIRM?** Email service for verification and reset (G5, G6).
7. **NEEDS YOUR YES.** Try `npm audit fix` on a branch and test the phone build (G12).
8. Ask a person who knows POPIA about allergen and diet data before real users (G14).
9. **DONE (local).** The 5xx handler no longer logs the message (G15), commit `f02e062` on `fix/security-v1a`. It goes out with the push in item 1.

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
- Post-quantum support of Render, Atlas, Lovable, Supabase and the phone's own network layer (UNKNOWN, section 10).
- A professional penetration test. This was a review and a local probe, not one.

## 9. Hosting checklist: certificates (run it every time we choose or move a host)

**Why this is here.** The owner sent a reel about website security certificates (the padlock behind HTTPS) and asked that it be used every time NutriTale is hosted or moved. What the reel says, as read from his screenshots in an earlier session: Chrome will block older P-256 certificate keys on 15 March 2027, new quantum-proof certificates follow later in 2027, and on managed hosting the certificate is "managed automatically".

**What is confirmed (read 6 Dec 2026).** The pages were read with the fetch tool, which returned stored copies dated 5 to 6 Dec 2026. Quotation marks below are the exact strings it returned. Re-read the pages before a deploy; the dates move.
- **The reel's P-256 date is real.** The Chrome Root Program posted on 4 Dec 2026 in the CCADB public group: "starting at 00:00:00 UTC on March 15, 2027, Chrome plans to block TLS server authentication certificates" when "any CA certificate in the chain has an ECDSA P-256 (secp256r1) key", expected in Chrome "164 and higher". It is the certificate authority's key that is blocked, not ours: "Subscriber keys are not affected at this time." A site whose chain has a P-256 CA key "should work with their CA or hosting provider to acquire and install a replacement certificate before March 15, 2027". The same post "strongly encourage[s]" moving server keys away from ECDSA P-256 and adopting the hybrid key agreement X25519MLKEM768.
- **Post-quantum certificates: no date yet.** The same post says "Chrome's plan for quantum-resistant HTTPS is Merkle Tree Certificates (MTCs)" and "We expect to accelerate this plan due to these recent events." It gives no production date. The reel's "2027" is therefore UNVERIFIED as a date.
- **Shorter certificate life is real.** CA/Browser Forum ballot SC-081v3 (cabforum.org, 11 Apr 2025): the longest allowed life of a TLS certificate falls from 398 days to 47 days, "starting in March 2026 and concluding in March 2029"; all its voting requirements are marked met (25 of 30 certificate issuers YES, 0 NO). The ballot page gives only those two end points. The steps come from DigiCert's page about the ballot (a vendor page, not the ballot): 200 days from 15 March 2026, 100 days from 15 March 2027, 47 days from 15 March 2029. This matches what I remembered earlier.
- **Not read:** Google's own post "Cultivating a robust and efficient quantum-safe HTTPS" (27 Feb 2026), which the Chrome post refers to, and Chrome's test root store for MTCs.

**What does not depend on the dates.** Certificate lifetimes are getting shorter, so a certificate installed by hand will expire unnoticed. NutriTale must never rely on one.

**The checklist (every host choice or move):**
1. The host issues and renews the certificate by itself. Read the host's own page and write down how (name of the feature, who renews, how many days before expiry). Not found = do not use that host for the API.
2. No certificate or private key in git, in the app, or in chat.
3. After a custom domain is pointed at the host, open it and confirm the padlock and the certificate's end date. Do it again after a month.
4. Check the certificate chain for an ECDSA P-256 CA key (Chrome blocks such chains from 15 March 2027, see above). Also ask or read which key type the host's own certificate uses and whether the host says it covers the 2027 changes. UNKNOWN until read; write the answer in `SECURITY_AUDIT.md`. How to read a chain is in section 10.4.
5. Set an alert that warns before a certificate expires (any monitor that checks the end date; none chosen, free option UNKNOWN).
6. HTTP goes to HTTPS, HSTS is on, and `curl -sI` against the real address shows both (also section 3, G10).
7. The phone app does not pin certificates in V1. Pinning breaks every time a certificate rotates, and rotation is about to get more frequent.
8. Record the date of the check and the host's answers in `SECURITY_AUDIT.md`, and re-read the sources if more than a few months have passed.
9. The host offers the hybrid post-quantum key exchange X25519MLKEM768, in the host's own words (section 10).

**Added to `CLAUDE.md` working rules as rule 6 on this branch** (after your "yes continue" of 6 Dec; one local commit, not pushed; edit or delete it if you do not want it, it is your file): "Before choosing or moving a host, or deploying, run the certificate and post-quantum checklist in `docs/SECURITY_PLAN_V1.md` sections 9 and 10 and ask the owner before the deploy."

## 10. Post-quantum security in every app we build (standing rule)

**Owner request (6 Dec 2026, evening):** use this security in the apps we build. Earlier he said to use "these two keys" every time. I read that as the two items on the last screenshot he sent: **ML-KEM** and **ML-DSA**. **Confirmed by the owner on 8 Dec 2026: yes, those two.** The rule below stands as written. ML-DSA still has nothing to replace in our code (access tokens use HS256, a shared secret), so it is a watch item, not a change.

### 10.1 What happened (read 6 Dec 2026)

1. **The headline is real.** The Hacker News (dated 3 Dec 2026) and CSO Online (3 Dec 2026) both report that on 2 Dec 2026 the NSA told owners, operators and vendors of National Security Systems to "immediately accelerate" their move to post-quantum cryptography. A joint statement the same day by the NSA, the Office of the National Cyber Director and CISA says the advances "do not present an immediate and widespread threat to that cryptography". The Hacker News lists eight companies that backed the guidance: Amazon, Anthropic, Apple, Cloudflare, Google, Microsoft, OpenAI and Oracle. I read the two news articles, not the NSA's own pages. At source: UNVERIFIED.
2. **"AI broke encryption" is not what the sources say.** The NSA "named neither the companies nor the affected algorithms" (CSO). No algorithm is confirmed broken. One cryptographer, Filippo Valsorda, wrote that 256-bit curves are "likely broken or much weaker than previously thought"; CSO says the NSA has not confirmed that. The Hacker News says Anthropic's published papers concern the maths behind ML-KEM and ML-DSA and that a review group judged the practical impact on those standards small for now (one source, not checked).
3. **What the NSA asks, as CSO describes it:** take an inventory of cryptography, flag "elliptic curves other than P-384 or P-521 for ECDH or ECDSA, EdDSA", assess risk, then triage and fix.

### 10.2 The two items (NIST, 13 Aug 2024, nist.gov)

- **ML-KEM (FIPS 203): the key exchange.** How two computers agree on a secret key for a connection. NIST: "intended as the primary standard for general encryption". It protects traffic that someone records today and tries to open later. On the web it is used together with the classic X25519 as a "hybrid", named **X25519MLKEM768**.
- **ML-DSA (FIPS 204): the signature.** Proves who made something. FIPS 205 (SLH-DSA) is the backup signature.
- NIST on when to start: "We encourage system administrators to start integrating them into their systems immediately."

### 10.3 What it means for each part of our apps

| Part | Today | Rule |
|---|---|---|
| Connection key exchange (ML-KEM), browser or phone to host | Done by the host's TLS, not by our code. Browsers that offer X25519MLKEM768 by default (Cloudflare docs): Chrome 131+, Firefox 132+ on desktop and 145+ on Android, Safari 26+. Vercel says it has had it on by default for inbound traffic since 7 Nov 2025. Render: UNKNOWN. | The host must offer it. Read the host's page and quote it (section 9, item 9). |
| The API's own connections (to Atlas) | Node 22 and 24 offer it, Node 20 does not (a developer's test post; Vercel says the same). Here: Node v22.23.5 with OpenSSL 3.5.9. **Checked locally:** a server set to accept only X25519MLKEM768 completed a handshake with Node's default client; a client limited to classic X25519 was refused. That tests Node, not Atlas. Whether Atlas accepts it: UNKNOWN. | Run Node 22 or newer. `node -p process.versions.openssl` must say 3.5 or higher. |
| Signatures (ML-DSA) | The API signs access tokens with HS256, a shared secret (HMAC), not a public-key signature. **Checked:** a search found no RSA, ECDSA, EdDSA, key-pair or signing code in `apps/api`, `apps/mobile`, `apps/web` or `packages` (6 Dec 2026, branch `fix/security-v1a`). So ML-DSA has nothing to replace today. | Do not swap HS256 for a public-key scheme "because of quantum". If a feature needs a public-key signature (another service checking tokens, signed webhooks, signed app updates), stop and ask the owner. ML-DSA support in Node and Expo libraries: UNKNOWN. Never use home-made or unreviewed crypto packages. |
| Public certificates (the padlock) | Not our choice. Chrome's plan is MTCs with no production date (section 9). Vercel's page says no publicly trusted post-quantum certificates exist yet and expects wider availability in 2027. | Section 9: automatic renewal, and no ECDSA P-256 CA key in the chain by 15 March 2027. |
| Passwords and stored tokens | Argon2id, SHA-256 hashes of refresh tokens, HMAC-SHA256 for log names. None is public-key cryptography, which is what the Chrome and NSA notices are about. The sources I read do not mention them. I changed nothing. | Keep as they are. Re-check if a source says otherwise. |
| Phone app | Uses the phone's own network layer. Whether it offers X25519MLKEM768: UNKNOWN. No certificate pinning (section 9, item 7). | Write no crypto in the app. Tokens in `expo-secure-store` (section 5). |
| Web app on a host | The host does TLS. Same as the first row. | Same as the first row. |
| Cortex Synapse and client websites (Lovable, Supabase) | Certificates and TLS belong to those platforms. Reading their settings for Cortex Synapse needs Tony's accounts, so say so and wait. | Record each site's result in its own notes. A public browser-side check exists (Cloudflare Radar, post-quantum page); how to use it: UNVERIFIED, not run here. |

### 10.4 The standing rule: run this every time we build, host or move an app

`bash scripts/security-check.sh` does items 1 and 2 for you and also runs the CLAUDE.md push scans, typecheck, tests and `npm audit`. Items 3 to 5 need a host.

1. **Inventory.** List every place the app uses public-key crypto (signing, key exchange, certificates). Today: none in our own code. Re-run the search when a feature touches tokens, webhooks, payments, uploads or app updates:
   `grep -rnE "RS256|ES256|PS256|EdDSA|generateKeyPair|createSign|createVerify|importSPKI|importPKCS8|createECDH|subtle\.(sign|verify|generateKey)" apps packages --include=*.ts --include=*.tsx --exclude-dir=node_modules`
2. **Runtime.** Node 22 or newer.
3. **Host.** Offers X25519MLKEM768, written down in the host's own words. If it does not: write "not offered" in `SECURITY_AUDIT.md` and ask the owner (move host, or accept for now).
4. **Chain.** No ECDSA P-256 CA key before 15 March 2027. To read a chain: `openssl s_client -connect HOST:443 -showcerts`, then run `openssl x509 -noout -text` on each CA certificate in it and read the line `ASN1 OID`: `prime256v1` is P-256, `secp384r1` is P-384. **Checked:** the reading step on two throw-away test certificates (P-256 printed `prime256v1`, P-384 printed `secp384r1`). **UNABLE:** against a live host, there is no outbound access here.
5. **Key exchange test from outside.** `openssl s_client -connect HOST:443 -groups X25519MLKEM768` needs OpenSSL 3.5 or newer on the machine that runs it. The one here is 3.0.13, so I could not try it. What the output says when it works: UNVERIFIED.
6. **No new public-key signature, new curve or custom crypto without the owner's yes.** If one is forced, the NSA advisory (as CSO describes it) flags curves other than P-384 or P-521, so P-256 is not the one to pick.
7. **Record** the date and the answers in `SECURITY_AUDIT.md`. Re-read the sources every few months: the NSA notice is days old and this is moving fast.

### 10.5 Not done and not checked

- Nothing in the code needed to change for this (rows 3 and 5 of the table). No code was touched.
- Not read: the NSA's own statement and advisory, Google's February 2026 Chrome post, Chrome's test MTC store.
- UNKNOWN: post-quantum support at Render, Atlas, Lovable and Supabase, and in the phone's network layer.
- "Two keys" means ML-KEM and ML-DSA: confirmed by the owner on 8 Dec 2026.
- The `CLAUDE.md` line (section 9) is added as rule 6 on this branch, local only. Remove it if you do not want it.

### Sources (read 6 Dec 2026)

- Chrome Root Program, "Chrome will soon block certificate chains that include P-256 CA keys", 4 Dec 2026: groups.google.com/a/ccadb.org/g/public/c/E4M_IG6VT_o
- CA/Browser Forum, ballot SC-081v3: cabforum.org/2025/04/11/ballot-sc081v3-introduce-schedule-of-reducing-validity-and-data-reuse-periods/
- DigiCert, "TLS certificate lifetimes will officially reduce to 47 days": digicert.com/blog/tls-certificate-lifetimes-will-officially-reduce-to-47-days
- The Hacker News, "NSA Urges Immediate Post-Quantum Migration After Undisclosed AI Cryptography Discoveries", 3 Dec 2026: thehackernews.com/2026/12/nsa-urges-immediate-post-quantum.html
- CSO Online, "NSA urges immediate post-quantum shift after AI labs report cryptography breakthroughs", 3 Dec 2026: csoonline.com/article/4256210/nsa-urges-immediate-post-quantum-shift-after-ai-labs-report-cryptography-breakthroughs.html
- NIST, "NIST releases first 3 finalized post-quantum encryption standards", 13 Aug 2024: nist.gov/news-events/news/2024/08/nist-releases-first-3-finalized-post-quantum-encryption-standards
- Cloudflare, post-quantum support page: developers.cloudflare.com/ssl/post-quantum-cryptography/pqc-support/
- Vercel, "Vercel's response to the NSA guidance on post-quantum cryptography": vercel.com/blog/vercels-response-to-the-nsa-guidance-on-post-quantum-cryptography
- dev.to user daan_acohen, "Is your Node.js app quantum-safe? Tracing PQC in TLS connections" (a developer's test, not an official source): dev.to/daan_acohen/is-your-nodejs-app-quantum-safe-tracing-pqc-in-tls-connections-10b8

