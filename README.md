# Nutritale-0.2
a professional, scalable, production-ready AI-powered food technology platform.

## Planning documents
- `docs/MASTER_PROMPT.md` — the full architecture, development and security prompt, plus the owner's addendum
- `ARCHITECTURE_AUDIT.md` — what currently exists and what needs changing
- `SECURITY_AUDIT.md` — MongoDB, API security and Postman test results
- `DEVELOPMENT_ROADMAP.md` — implementation phases and outstanding work
- `CLAUDE.md` — rules for every agent and person, including the push checklist
- `docs/DESIGN_BRIEF.md` — V1 scope, brand tokens, motion system, the six screens and the accessibility review
- `docs/research/` — sourced research notes behind the design brief
- `design/prototype/` — source of the clickable prototype (one file per screen)
- `docs/AGENT_JOBS_V1.md` — build jobs for the owner's agents, and which UI library goes in the web app and which in the phone app
- `docs/DATABASE_PLAN.md` — the database plan for V1 and V2: collections, source and licence fields, data sources, build order (draft, 6 Dec 2026)
- `docs/SECURITY_PLAN_V1.md` — security for V1: what was checked, what is fixed, open gaps, rules for new routes and the apps, owner to-dos (draft, 6 Dec 2026)

## Code (monorepo, npm workspaces)
| Folder | What |
|---|---|
| `apps/mobile` | Expo SDK 58 app (Expo Router, five tabs, public `/welcome`) |
| `apps/web` | Next.js 16 landing page (Tailwind v4, `motion`, lucide) |
| `apps/api` | Express + TypeScript API skeleton (`/health`, env validation, security middleware). No database connected. |
| `packages/shared` | `@nutritale/shared`: colour, type, shape and motion tokens, plus a WCAG contrast test |
| `packages/catalogue-search` | `@nutritale/catalogue-search`: locale-aware ingredient search ("no dead end" ladder) with an en-ZA / en-GB / en-US seed |
| `packages/markets` | `@nutritale/markets`: country settings (ZA, GB, US): locale, currency, units and each country's allergen list |

Needs Node 20 or newer. From the repo root:
```
npm install
npm run typecheck
npm test
npm run lint
```

## Open task for agents: sample barcodes for Jerry (NutriGraphAPI)

Added 5 Dec 2026 from the owner's voice call. Read `CLAUDE.md` first.

**Why.** Jerry from NutriGraphAPI emailed the owner twice (8 Nov and 1 Dec 2026). His service looks up packaged foods by barcode and returns nutrition, ingredients and allergen flags. NutriTale needs a food database for scanned packaged food. Jerry offers a free developer tier and says he will run 2 or 3 sample barcodes to show the results. The owner wants to take him up on it and reply soon.

**What Jerry asked for.** 2 or 3 product barcodes. The owner has none to hand, so the agents build a way to collect them.

**What is known and what is not.**
- Known from his emails: barcoded packaged products only (no recipes, dishes or loose ingredients); free tier of 1,000 lookups a month.
- Owner believes the database holds about 6.5 million products. That is the owner's figure, not seen in the emails. UNKNOWN until Jerry confirms.
- UNKNOWN: how well South African products are covered, the paid price, and the licence terms (can results be stored and cached?).

**Job J05 (Builder agent, own branch)**
1. Build a small barcode capture tool. A script or a simple page is enough; no database and no Jerry API call yet. The owner types in or scans 3 to 5 barcodes from real packaged foods he can see. The tool checks each EAN-13 check digit, rejects bad ones, removes duplicates, and prints a plain list ready to paste into an email.
2. Never invent a barcode. Every barcode must come from a real product the owner holds or sees. Made-up codes waste Jerry's time and would fail his lookup.
3. Add a unit test for the check-digit rule, using at least one valid and one invalid code.
4. Finish line: tests pass, `npm run typecheck` and `npm run lint` pass, and the tool prints a clean list.

**Job J06 (Writer agent): draft the reply, do not send it**
- Short and honest: the owner is building NutriTale, wants to test NutriGraphAPI on packaged foods, and sends the barcodes from J05.
- Ask Jerry: what the free tier includes, the price after it, whether South African products (barcodes starting 600 or 601) are covered, whether results may be stored, and the size of the database.
- The draft goes to the owner. **Nothing is sent to Jerry without the owner's yes** (see `CLAUDE.md`, working rule 3).

**Rules for this task**
- Any API key Jerry issues stays out of git. It goes in `.env`, which is ignored.
- Report with the checklist layout and status words from `CLAUDE.md`.

Status (22 Nov 2026): V1 scope decided. Monorepo scaffold added (jobs J01 to J04, see each app's README for what was and was not verified). Audit results are filled in only where a check really ran.
