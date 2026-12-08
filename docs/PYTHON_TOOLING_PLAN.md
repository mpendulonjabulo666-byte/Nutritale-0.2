# PYTHON_TOOLING_PLAN.md: free scripts for the repeating jobs

**Status: DRAFT for the owner's approval. Planning only. Nothing in this file has been built or run on the owner's machine.** Written 8 Dec 2026 from the owner's voice planning call. AI tools were used and this file says so on purpose.

Labels: **Checked** = ran in the planning session and the output is quoted. **UNKNOWN** = not found or not tried. **CONFIRM?** = a choice for the owner. **NEEDS YOUR YES** = new packages, spending, keys, Atlas writes or pushing.

## 1. Goal

1. Stop paying tokens for work a program can do: counting, comparing, cleaning, checking fields, measuring photos.
2. Agents then read a short summary (40 lines or fewer, the existing `.agent-reports/` rule) and spend tokens only on judgment: which recipe to rewrite, whether a licence looks risky, whether a fix is right.
3. Let the owner learn Python on real project data, for AI engineering, while the project gets built.

Order of work, as the owner set it: finish the database plan first, then the APIs, then the front end. These scripts serve the database first.

## 2. Rules

1. **Own folder.** Scripts live in `tools/` at the repo root, never inside `apps/` or `packages/`. Output goes to `tools/out/` (git-ignored). Inputs are opened read-only.
2. **No secrets.** Keys come from environment variables, are never printed, never written to output and never committed.
3. **Zero tokens while running.** No script calls an AI service. Only the short summary file is read by an agent.
4. **Same input, same output.** No randomness, no clock in the results (a date in the header only).
5. **Every script has a test**, including a planted fault it must catch (for example a duplicate recipe). A script that only ever printed "all good" is not trusted.
6. **Explain it.** For each script the owner reads it line by line, changes something, breaks it on purpose, and can say what each part does. This is the learning method and the interview answer. Say plainly that AI tools helped write it.
7. **Scraping only where allowed.** No scraping is planned. The three open recipe repositories are plain Markdown files on GitHub, so they are cloned at a pinned commit, not scraped. If a site with no download is ever needed: read its terms and `robots.txt` first and write the answer in the plan, and the owner says yes.
8. **Photos.** A script never makes someone else's picture "ours". Enhancing a copy does not change who owns it. Allowed sources: the owner's own photos, pictures whose licence allows commercial use (public domain or CC0) with the licence stored per image, and user uploads with permission later. This matches `DATABASE_PLAN.md` section 6, rule 7. Enhancement stays within the app rule: brightness, colour and crop only, never changing the food.
9. **New packages need the owner's yes** (repo rule). The list in section 3 is the proposal.

## 3. Toolbox (proposal)

Versions and licences were read from the package metadata after a test install in a throw-away environment on 8 Dec 2026 (Python 3.13.18). **Checked: it installs there. UNKNOWN: the Python version on the owner's machine.** The newest releases need Python 3.11 or newer (pandas, Pillow, matplotlib), and NumPy 2.5.5 needs 3.12 or newer, so pin versions in a `requirements.txt` after the owner runs `python3 --version`.

| Library | Job here | Version checked | Licence (as the package states it) | Stage |
|---|---|---|---|---|
| Requests | Download from APIs and files | 2.34.2 | Apache-2.0 | V1 |
| Pandas | Count, clean, compare tables | 3.1.2 | BSD-3-Clause | V1 |
| NumPy | Numbers underneath Pandas and OpenCV; quick maths such as averaging brightness | 2.5.5 | BSD-3-Clause and others | V1 |
| Pillow | Resize, crop, brightness and colour of licensed photos | 13.0.0 | MIT-CMU | V1 |
| Matplotlib | Charts of data health (missing licences, recipes per cuisine) saved as images | 3.11.2 | Matplotlib licence (PSF-based) | V1 |
| Seaborn | Nicer statistical charts on top of Matplotlib | 0.13.2 | BSD | optional |
| OpenCV (headless build) | Photo quality gate: blur, darkness, resolution | 5.1.0.95 | Apache-2.0 | optional |
| Beautiful Soup | Read HTML or XML pages | 4.15.0 | MIT | backup only, rule 7 |

Notes. OpenCV measures technical quality only; it cannot say whether a dish looks appetising or shows the right recipe, so a person reviews the final photo picks. The OpenCV wheel may bundle other libraries with their own licences: UNVERIFIED, so keep OpenCV in scripts on the owner's machine and never inside the shipped app. TensorFlow is not on this list: the NutriTale model is fine-tuned with LoRA in Colab, which usually uses PyTorch and Hugging Face tools. Decide later, when the model work starts (`claude/nutritale-ai-training-brief.md`).

## 4. Repeating jobs that become scripts

| # | Job | Today | Tool | Needs |
|---|---|---|---|---|
| T1 | Recipe census and duplicate finder (section 5) | Not done as a script | Pandas | Cloned repos at pinned commits |
| T2 | Provenance check: every record has the section 5 fields of `DATABASE_PLAN.md` | Planned as a test in DB-2 | Python or TypeScript test | DB-2 |
| T3 | Push checks: hidden characters, secrets, typecheck, tests, audit | `scripts/security-check.sh` exists on `fix/security-v1a` | Shell | Push of that branch |
| T4 | Recipe flags: non-metric units, no allergens, outside source cited | Done by hand once | Pandas | T1 |
| T5 | Photo quality gate | None | Pillow, OpenCV, NumPy | Photo set and licences (D11) |
| T6 | Photo licence record check: no image without a licence or permission | Planned in DB-6b | Pandas | DB-6b |
| T7 | Nutrition coverage: every shown nutrient has a source and says "Estimated" | Planned in DB-5 | Pandas | DB-5, Atlas yes |
| T8 | Data-health charts | None | Matplotlib, Seaborn | T1 to T7 |

What stays with agents or the owner: whether a recipe is healthy, whether a licence is safe, whether a fix is right, and every decision that spends money.

## 5. Script T1 design: `tools/recipe_census.py` (design only)

**Inputs.** Paths to the three cloned repositories (Public Domain Recipes, based.cooking, foss.cooking) and the commit hash of each, passed as arguments. The script refuses to run if a path is missing or the commit differs from the one given.

**Steps.**
1. Walk the Markdown files; record repository, path, title, word count, ingredient and step counts. The three repositories format recipes differently: UNKNOWN until the files are read, so the parser is written against the real files and tested on samples of each.
2. Find duplicates across repositories: exact match on normalised text, then near-matches with a similarity score (standard library `difflib`, no new package).
3. Flag per recipe: non-metric units, no allergen words, cites or copies an outside source (phrases such as "adapted from", "source", links).
4. Count image files by content hash, so the same picture in two repositories counts once.
5. Write `tools/out/recipes.csv` (everything) and `.agent-reports/recipe-census.md` (40 lines or fewer: totals, per-repository counts, duplicate groups, flag counts, ten examples per flag). Optional chart PNGs.

**Finish line (acceptance test).** The script reproduces the numbers already in `DATABASE_PLAN.md` section 6 (446 recipes of which 5 cite outside sources, median length 199 words, about 235 distinct image files) or explains each difference. Those numbers were counted by hand on 6 Dec 2026, so a mismatch means one of the two counts is wrong, and that is useful to know.

**Tests.** A fixture folder with a planted duplicate, a planted outside citation and a recipe with imperial units; the script must flag exactly those. Running twice gives identical output.

**Limits.** A keyword check cannot find copies that carry no note. The census does not judge healthiness or safe cooking temperatures.

## 6. Agent roles (CONFIRM?)

The builder, tester and code-checker definitions in `.claude/agents/` were written for the TypeScript app and API. A Python script needs its own small job definition: the builder writes it, the tester runs the planted-fault test, the code-checker reads it for hidden characters, secrets and network calls. Adding that definition is an edit to files the owner owns: NEEDS YOUR YES.

## 7. Order and risks

1. DB-1: the owner answers the open items (`DATABASE_PLAN.md` section 8). Most of the plan waits on these.
2. DB-2: the field types and the `nutritale-own` tag, no database. Then T1 and T2.
3. DB-3, DB-5: Atlas writes and the USDA key: NEEDS YOUR YES.
4. Then the APIs for the new routes (twelve-case security matrix per route), then the front end.

Risks, plainly: 25 Dec 2026 is 17 days away from this date and several steps wait on the owner or on a third party (the MRC reply on SAFOODS is UNKNOWN). Scripts save tokens, not calendar time. The first script should be the one that unblocks a decision, which is T1: it answers the recipe count and the "use the open pool or not" question.

## 8. Not checked

- Python version and free disk on the owner's machine.
- Whether the owner's machine can install OpenCV (it may be slow or fail on an older Mac): UNKNOWN.
- The layout of the recipe files in each repository.
- Current terms of every source: re-read them the day before building (`DATABASE_PLAN.md` section 6).
