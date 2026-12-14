# DATABASE_PLAN.md: the database comes first (V1 and V2)

**Status: DRAFT for the owner's approval.** Written 6 Dec 2026 from the owner's voice call and from sources read in the planning sessions. AI tools were used and this file says so on purpose. No check result in `SECURITY_AUDIT.md` or `ARCHITECTURE_AUDIT.md` is changed by this file.

**Owner decision (6 Dec 2026, voice call):** start with the database, and plan V1 and V2 data together. This file is the single place for data decisions. `DEVELOPMENT_ROADMAP.md` Phase 2 points here.

Labels: **Checked** = read on the source's own page or in this repository on the date given. **UNVERIFIED** = only a third-party page, or not re-read. **UNKNOWN** = not found; the line says how to find out. Status words from `CLAUDE.md`: DONE, FAILED, UNABLE, WAITING, CONFIRM?, NEEDS YOUR YES, UNKNOWN.

---

## 1. Rules for anyone reading or editing the plan (PROPOSED, owner approves)

`CLAUDE.md` is the owner's file, so these are proposals, not rules yet.

1. Before you read or edit a plan document, run `git fetch` and read it from `origin/main` (`git show origin/main:<path>`). A local branch can be days old and hold an older plan.
2. Feature branches do not edit the decisions table in `DEVELOPMENT_ROADMAP.md`. Decisions go in a docs-only branch. On 6 Dec 2026 two branches, `fix/j07a` and `feat/j12-pantry`, both conflicted with `origin/main` on that file because they carried old copies of its rows.
3. Data decisions go in this file, not in three places.

## 2. What exists today (Checked on `origin/main`, commit `1a6517b`, 6 Dec 2026)

- MongoDB is the database (D1). Hosting rule: free tiers first, database on MongoDB Atlas (D14). One Atlas project "Nutritale" with a least-privilege user `nutritale_app` (`readWrite` on `nutritale`), per `ARCHITECTURE_AUDIT.md`. Free-tier limits: UNKNOWN there and UNVERIFIED in D14. Read Atlas's free-tier page before any import.
- `apps/api` on `main` is a skeleton: `/health`, env validation, security middleware. The README says no database is connected.
- `packages/catalogue-search` holds the search ladder and an in-memory seed of 45 entries plus 35 substitute links (corrected 13 Dec 2026: the earlier "80 entries" counted every `id:` line, and substitute links use `id:` too; all 45 entry ids are distinct). The `Ingredient` type has `id`, `names` per locale, `category`, `aliases` and `substitutes`. It has **no source, licence or trust fields**.
- `packages/markets` holds country data for ZA, GB and US as code (D12).
- Not on `main`: a local branch `fix/j07a` has users and sessions repositories with a MongoDB implementation. Its own README says it was never run against a database. UNVERIFIED.
- No food, recipe or pantry collection exists anywhere.

## 3. Principles (each one comes from a rule already in this repo or from the owner)

1. **Own data is the spine.** Outside data supports it and is never trusted above it.
2. **Every record says where it came from.** Fields in section 5.
3. **Nutrition is never shown without a source, and is marked "Estimated"** (`docs/AGENT_JOBS_V1.md`, rule 4).
4. **Allergens come only from NutriTale's own recipe data**, added by hand and reviewed. Never from an imported nutrition table or an API (owner's plan, 24 Nov 2026).
5. **Open Food Facts lives in its own collection and is never merged into NutriTale records.** Its licence has a share-alike duty that could force publishing a merged database (D8, OPEN).
6. **Nothing is written to Atlas without the owner's yes** (`CLAUDE.md`, working rule 3). Work first against a separate test database.
7. **Country differences are data.** Ingredient names, allergen lists and units per market (D12).
8. **Nothing in this plan needs Tony's accounts.** His Supabase and Lovable accounts belong to Cortex Synapse. NutriTale uses MongoDB Atlas.

## 4. Collections, V1 then V2

The 16 collections in `docs/MASTER_PROMPT.md` stay. New ones are marked **NEW**.

| Collection | Release | Holds | Source rule |
|---|---|---|---|
| `users`, `user_preferences` | V1 | Accounts, market, locale, allergens, diets | n/a |
| `sessions` | V1 | Refresh-token families (on branch `fix/j07a`) | n/a |
| `data_sources` **NEW** | V1 | One entry per source in section 6: licence, terms link, date the terms were read, caching rule, attribution text, status | Every record points here with `sourceId`. Switching a source off is one change. |
| `ingredients` | V1 | What the user searches and adds (the `Ingredient` type): names per locale, category, aliases, substitutes, hand-reviewed allergen tags | Provenance fields (section 5). `food_catalogue` vs `ingredients`: the master prompt lists both and does not say how they differ. UNKNOWN. Proposal: `ingredients` is the V1 search catalogue, and packaged products go to their own V2 collections below. CONFIRM? |
| `nutrition_facts` **NEW** | V1 | Nutrients per ingredient, per source, per market. One ingredient can have rows from several sources. | Shown as "Estimated" plus the source name. A USDA row is US data and is flagged as not South African. |
| `recipes` | V1 | Own library, with ingredient ids, quantities, numbered steps, diets, allergens, required and optional equipment ids (section 4a), photo reference | Provenance fields. Shown in the app only when `verified` is true (CONFIRM?). |
| `recipe_candidates` **NEW** | V1, optional | Raw imports from open recipe collections, waiting for review. Never shown in the app. | Provenance fields. Leaves this collection only by a person rewriting and reviewing. |
| `pantry_items`, `saved_recipes`, `shopping_lists`, `shopping_list_items` | V1 | Per-user data. Ownership checked on every read and write. | n/a |
| `assets` **NEW** | V1 | Photo metadata: owner, licence, credit, permission note (D11). Covers recipe photos and equipment photos. | No photo ships without a licence or a written permission on record. |
| `equipment` **NEW** | V1 (first draft) | Kitchen items: names per locale, category, photo reference (section 4a) | Provenance fields. Photo through `assets`. |
| `user_equipment` **NEW** | V1 (first draft) | The equipment each user says they have | Per-user. Ownership checked on every read and write. |
| `audit_logs` | V1 | Security events | n/a |
| `meal_plans`, `food_chats`, `food_chat_messages`, `subscriptions`, `notifications` | Later | Planner, chat, billing, reminders (D2 puts them outside V1) | Not designed here. |
| `products_off` **NEW** | V2 | Open Food Facts products by barcode | Separate collection, ODbL, attribution shown. Droppable in one step. |
| `product_lookups` **NEW** | V2 | Live NutriGraphAPI answers | TTL index of 24 hours (their site says cache up to 24 hours; legal page UNREAD). Attribution shown. |
| `stores` | V2 | Verified shops only, wording "likely stocked", never "in stock" | Map provider and licence per D5 (OPEN). |

Country settings stay in `packages/markets` as code, not in the database.

## 4a. Kitchen step: "what's in your kitchen" (added 6 Dec 2026, owner's voice call)

**The owner's flow:** the person first picks the equipment they have in their kitchen. Then the app asks "What do you want to cook?". Then it shows what they can make, what they have and what is missing. It builds on the pantry and the "have / missing" list on the recipe page (`docs/PAGES_V1.md`, page 7).

**What the database needs for it**

1. **An `equipment` list.** Suggested starting list of about 20 common items, for the owner to change: pot, saucepan, frying pan, baking tray, oven, hob, microwave, kettle, air fryer, pressure cooker, rice cooker, blender, mixing bowl, chopping board, knife, grater, whisk, wooden spoon, colander, rolling pin. A short list means every photo can be checked.
2. **Equipment tags on every recipe**, split into required and optional. The open recipe pool has none, so they are added by hand during the rewrite and reviewed. Whether the legacy recipes have any: UNKNOWN.
3. **A photo for every item.** Owner decision, 6 Dec 2026: real, premium-looking photos, not simple icons. Every photo needs a record in `assets` before it ships (D11). Options: the owner's own photos (safest); Unsplash with the photographer credited; Wikimedia Commons, whose licence differs per file. What was read about Unsplash and Pexels came from one third-party blog (UNVERIFIED), so read each provider's own terms first.
4. **A matching rule.** A recipe counts as cookable when the user has all its required equipment. Missing required equipment is shown as missing, never hidden. Missing optional equipment shows as a note.

**V1 (first draft). Owner decision, 14 Dec 2026:** the kitchen step and equipment are in the V1 first draft. This adds to the first V1 scope in D2 (accounts, catalogue and search, pantry, recipes and shopping list), so `docs/PAGES_V1.md` and D2 still need the owner's update (section 9, item 4). The starting equipment list above is still a suggestion for the owner to change or approve.

## 5. Fields every imported or hand-made record carries

| Field | Meaning |
|---|---|
| `sourceId` | Entry in `data_sources`. Hand-made records use `nutritale-own`. |
| `sourceRef` | Where inside the source: a URL, an ID, or a repository and commit. |
| `licence` | Licence name as the source states it, for example `Unlicense`, `OGL-3.0`, `ODbL-1.0`. |
| `attribution` | The exact text to show, if the licence needs one. Empty if none. |
| `retrievedAt` | Date the record was taken from the source. |
| `trustRank` | Lower is more trusted. PROPOSED scale: 1 NutriTale own and verified, 2 government table (USDA, CoFID, SAFOODS), 3 open recipe pool rewritten and reviewed, 4 community database (Open Food Facts), 5 live third-party API (NutriGraphAPI). The master prompt asks for a trust ranking and gives no scale. CONFIRM? |
| `verified`, `verifiedBy`, `verifiedAt` | A person has reviewed it. Imports start as `false`. |
| `market` | `ZA`, `GB`, `US` or `*`. |
| `updatedAt` | Last change. |

## 6. Sources and their rules

Page copies read in the planning sessions were dated between 22 Oct and 5 Dec 2026. Re-read a source's terms on the day before you build on it.

| Source | Use | Release | Terms | Status |
|---|---|---|---|---|
| NutriTale own | Ingredients, recipes, allergens | V1 | Owner's own | Spine |
| USDA FoodData Central | Nutrition per ingredient | V1 | "Public domain and not copyrighted"; asks you to name FoodData Central. Free data.gov key. 1,000 requests an hour per IP. Foundation and SR Legacy are the sets to start with. Total number of foods: UNKNOWN. | Checked |
| UK CoFID | Nutrition for the GB market | V1 at GB launch | Open Government Licence v3.0. Last updated 19 Mar 2021. | Checked |
| SAFOODS (SAMRC) | Nutrition for South Africa | V1 target | Whether the data may be used in an app: UNKNOWN | WAITING. The owner emails the MRC SAFOODS unit for written terms. |
| Public Domain Recipes, based.cooking, foss.cooking | Raw material for rewritten recipes | V1, optional | Unlicense in all three repositories. Two of the three also say contributors waive ownership. These are largely **one pool of about 450 recipes**. Some entries cite or copy outside sources. Median length 199 words, mostly US units, no allergens, no South African or "healthy" tags. | Checked 6 Dec 2026. Not verified as a library. |
| GrimGrains | none | none | Creative Commons BY-NC-SA 4.0. Non-commercial. | Excluded |
| Wikibooks Cookbook | none | none | CC BY-SA 4.0, share-alike | Not used |
| TheMealDB, Edamam | none | none | Commercial and storage terms: UNKNOWN | Not used |
| Open Food Facts | Packaged products by barcode | V2 | ODbL, DbCL, images CC BY-SA 3.0. Attribution and share-alike. Whether you may store a copy commercially: UNKNOWN. | D8 OPEN |
| NutriGraphAPI | Barcode lookups | V2 | Free tier 1,000 calls a month. Paid plans start at $399 a month. Their site says cache up to 24 hours. Legal page UNREAD. | UNKNOWN. The owner reads it in a browser. |
| OpenStreetMap, Overture Places, Google Places | Store locations | V2 | OSM: ODbL. Overture: mostly CDLA Permissive 2.0. Google: `place_id` may be cached; latitude and longitude only up to 30 days; not for use with a non-Google map. South African shop coverage: UNKNOWN. | D5 OPEN |
| Photos | Recipe images | V1 | Per provider and per file. | D11 OPEN |
| SA labelling regulations (Department of Health, Government Gazette on gov.za) | The legal list of common allergens for South Africa, read by a person, never imported as data. Groups go into NutriTale in our own words with a citation; no regulation text is copied into the app or data (owner, 14 Dec 2026). | V1 | gov.za terms: non-commercial informational or reference use; commercial use needs written permission from GCIS. robots.txt does not block the PDFs. Fetched 14 Dec 2026 by `tools/fetch_source.py` from `https://www.gov.za/sites/default/files/gcis_document`: R146 of 1 Mar 2010, Gazette 32975 (`/201409/32975146.pdf`, sha256 `15de0a5d7ab3480e...`; scanned pages, read by local OCR and checked against the page images); drafts GN R2986 of 31 Jan 2023 (`/202301/47965rg11535gon2986.pdf`, `e6f590d1bc3f5927...`), GN R3287 of 14 Apr 2023 (`/202304/48428rg11572gon3287.pdf`, `8c78a431d2c2ee53...`), GN R3320 of 21 Apr 2023 (`/202304/48445rg11574gon3320.pdf`, `1f17d93e900d156d...`). | R146 is a final regulation. The three 2023 notices are drafts for comment. Owner confirms the list before it enters data. |

### Rules for using the open recipe pool, if the owner chooses to

1. Skip any recipe that cites or says it was adapted from an outside source. Five of the 446 say so, and a keyword check cannot find copies with no note.
2. Rewrite each recipe in full: beginner steps, metric units, safe cooking temperatures checked by a person who cooks.
3. Add allergens by hand per recipe.
4. Apply the healthy-only rule from the legacy app (Phase 3).
5. Record `sourceRef` as repository and commit, and keep `verified: false` until a person has reviewed it.
6. Say in the app that recipes are adapted from open collections. Keep the AI disclosure for any AI-assisted rewrite.
7. **Photos from these repositories** (owner asked on 6 Dec 2026 whether they can be extracted). There are about 235 distinct image files across the three repositories (counted by content, 6 Dec 2026), not the sum of each repository's count, because the repositories overlap. The READMEs say contributors waive ownership of images, but where each picture came from is UNKNOWN. Extract only pictures whose origin has been traced, give each an `assets` record, and leave out any whose origin is unclear. How much checking is enough is the owner's call.

## 7. Build order (database first)

Each step names its finish line. A step is DONE only when its tests ran and passed in the current session. Steps that touch Atlas or a key say **NEEDS YOUR YES**.

| Step | Job | Finish line | Status |
|---|---|---|---|
| DB-1 | Owner answers the open items in section 8 | Written answers | WAITING |
| DB-2 | Types for the section 5 fields and the `data_sources` register, in one package. No database. Tag every seed entry `nutritale-own`. | Typecheck and tests pass; a test fails if any seed entry lacks the fields | NOT STARTED |
| DB-3 | Test database on Atlas: collections, JSON schema validation, unique indexes, a TTL index for lookups | A script creates them in a test database, separate from any real data | NEEDS YOUR YES |
| DB-4 | Seed script loads the catalogue into the test database. The API reads the catalogue from it (decision D10 decides the search method). | Postman collection 4 passes | NOT STARTED |
| DB-5 | Nutrition: USDA Foundation and SR Legacy, matched to ingredient ids | Every shown nutrient has a source and says "Estimated". Atlas storage checked first. | NEEDS YOUR YES (data.gov key in `.env`, never in git) |
| DB-6 | Recipes: count the legacy library, port it, then the optional open-pool route into `recipe_candidates` | Each published recipe has full steps, allergens and `verified: true` | NOT STARTED |
| DB-6b | Kitchen step data: the `equipment` list, equipment tags on recipes, one `assets` record per photo, and any traced recipe photos from the open repositories (section 6, rule 7) | No photo without a licence or permission on record. Every published recipe has its equipment tags. | NOT STARTED. V1 first draft (owner, 14 Dec 2026). Needs the owner's photos or a provider choice. |
| DB-7 | SAFOODS nutrition | Written terms from the MRC | WAITING |
| DB-8 | CoFID for the GB market | GB launch | Later |
| DB-9 | V2: Open Food Facts in `products_off` | D8 closed; a legal read | Later |
| DB-10 | V2: NutriGraphAPI lookups in `product_lookups`, 24-hour TTL | Legal page read by the owner | Later |
| DB-11 | V2: stores | D5 closed; shop coverage tested for Newcastle | Later |

Free Python scripts for the repeating jobs (recipe census, field checks, photo quality gate) are planned in `docs/PYTHON_TOOLING_PLAN.md` (DRAFT, nothing built).

## 8. What the owner has to do or decide

1. Email the MRC SAFOODS unit for written terms (an agent can draft it).
2. Confirm the South African allergen list (summary in our own words; checked 14 Dec 2026). **R146 of 2010** (final; by its own commencement rule in force about 12 months after publication, so from about March 2011) lists 8 common allergen groups: egg, cow's milk, crustaceans and molluscs as one group, fish, peanuts, soybeans, tree nuts (eight named nuts) and significant cereals (wheat including spelt and kamut, rye, barley, oats and their crossbreeds such as triticale). Goat's milk is labelled like a common allergen. Sulphites are not in its allergen definition; sulphur dioxide and related preservatives are declared as additives, with an exemption below 10 mg/kg. **The 2023 drafts** (R2986, R3287, R3320) would split crustaceans and molluscs into two groups (9) and add sulphites to the definition; each would repeal R146 two years after final publication. No final version of the drafts was found on gov.za or health.gov.za. Gazette notice 6556 of 29 Aug 2025 is a Department of Forestry, Fisheries and the Environment food loss and waste strategy; it mentions labelling only for date marks and does not make any draft final. Open: whether amendments R1091 of 2010 or R45 of 2012 changed the allergen definition (UNKNOWN; R45 is reported to change the address definition). Nothing enters the data until the owner confirms.
3. Read NutriGraphAPI's legal page in a browser and say what it allows about storing data. Keep the key out of chat and out of GitHub.
4. Read Open Food Facts's full terms (D8).
5. Count the recipes in the legacy app's database.
6. Decide whether the open recipe pool is used at all.
7. Say whose photos launch with the app (D11).
8. Confirm the meaning of `food_catalogue` against `ingredients`, the trust scale, and whether unverified recipes may show.
9. Say yes before any write to Atlas (DB-3, DB-5).
10. Change or approve the starting equipment list (section 4a). Decided 14 Dec 2026: the kitchen step is in the V1 first draft.
11. Say whose photos are used for equipment and recipes, and how much checking a recipe photo needs before it is used.

## 9. Conflicts found in the existing plan documents (6 Dec 2026)

1. The `README.md` Jerry task uses job numbers **J05** and **J06**. `docs/AGENT_JOBS_V1.md` already gives J05 to the Designer (missing states) and J06 to the Builder (mobile screens). Two different jobs share each number. Not changed here, because agents may already be working under those labels. The owner picks new numbers.
2. `DEVELOPMENT_ROADMAP.md` Phase 2 lists the catalogue schema and imports after accounts and security. This file moves them first. The roadmap now points here.
3. Barcode scanning is outside V1 (D2). The Jerry task only collects sample barcodes to test a source, which does not conflict if kept to that.
4. The kitchen step (section 4a) is in neither `docs/PAGES_V1.md` nor D2. The owner put it in the V1 first draft on 14 Dec 2026, so the page list and the scope decision need the owner's update. Not changed here.

## 10. Not checked

- Atlas free-tier limits (storage, connections, backups, transactions).
- Open Food Facts full terms, NutriGraphAPI legal terms, TheMealDB and Edamam terms.
- Counts of foods or products in USDA, CoFID, Open Food Facts and NutriGraphAPI.
- South African coverage in Open Food Facts, NutriGraphAPI, OpenStreetMap and Overture.
- Who owns each image in the open recipe repositories, (235 counts distinct files by content, so the same picture saved twice in different sizes would count twice).
- Unsplash, Pexels and Wikimedia Commons terms, read from their own pages. Only a third-party blog was read.
- Whether the legacy recipes carry any equipment information.
- Whether a lawyer's read is needed before using a public-domain pool in a paid app. This file is not legal advice.
