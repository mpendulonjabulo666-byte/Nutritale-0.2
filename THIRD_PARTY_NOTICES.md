# THIRD_PARTY_NOTICES.md

NutriTale copies a small number of agent skill files from two open-source projects. The files are copied without any change. This page names the owners, the licences and the exact versions, so anyone can check them.

This page and the rest of the skill setup were written by an AI session working for the owner (see `CLAUDE.md`, "AI disclosure stays"). The skill texts themselves were written by the authors named below.

## 1. ECC (MIT licence)

- Copyright (c) 2026 Affaan Mustafa. Upstream: `affaan-m/ECC` (named in its `package.json`).
- Copied from the owner's fork `mpendulonjabulo666-byte/ecc` at commit `4adeee6732a12d1540f49a4d50a38ce8c97f9a53` (19 Nov 2026). On 6 Dec 2026 the fork's files were identical to upstream at that same commit.
- Licence text: `third_party/licenses/ECC-MIT-LICENSE.txt`.

| Installed as | Copied from (path in the ECC repo) |
|---|---|
| `.claude/skills/react-native-patterns/SKILL.md` | `skills/react-native-patterns/SKILL.md` |
| `.claude/skills/accessibility/SKILL.md` | `skills/accessibility/SKILL.md` |
| `.claude/skills/click-path-audit/SKILL.md` | `skills/click-path-audit/SKILL.md` |
| `.claude/skills/silent-failure-hunter/SKILL.md` | `agents/silent-failure-hunter.md` (an upstream agent file, used here as a skill; the text is unchanged, only the location differs) |

## 2. Strix (Apache License 2.0)

- Upstream: `usestrix/strix` (`strix-agent`, Apache-2.0 per its `pyproject.toml`).
- Copied from the owner's fork `mpendulonjabulo666-byte/strix` at commit `a0f8ea2cd379c4bf56e665d3db2ba8a4f7c0683c` (18 Oct 2026). The fork has no commits of its own. It is older than upstream: on 6 Dec 2026 upstream was at `8215c779`. Three of the files below differ from upstream's current versions (`idor`, `nosql-injection`, `counterevidence`). The older versions were kept on purpose, because the newer `counterevidence` contains template tags (`{% if ... %}`) that do not belong in a plain skill file.
- Licence text: `third_party/licenses/strix-Apache-2.0-LICENSE.txt`. The Strix repository has no `NOTICE` file.
- Changes made by NutriTale: none to these files. Each is a byte-for-byte copy (checked with SHA-256 on 6 Dec 2026). Only the file name changed: a module `strix/skills/<group>/<name>.md` is stored as `.claude/skills/<name>/SKILL.md`.

| Installed as | Copied from (path in the Strix repo) |
|---|---|
| `.claude/skills/authentication-jwt/SKILL.md` | `strix/skills/vulnerabilities/authentication_jwt.md` |
| `.claude/skills/idor/SKILL.md` | `strix/skills/vulnerabilities/idor.md` |
| `.claude/skills/mass-assignment/SKILL.md` | `strix/skills/vulnerabilities/mass_assignment.md` |
| `.claude/skills/nosql-injection/SKILL.md` | `strix/skills/vulnerabilities/nosql_injection.md` |
| `.claude/skills/broken-function-level-authorization/SKILL.md` | `strix/skills/vulnerabilities/broken_function_level_authorization.md` |
| `.claude/skills/information-disclosure/SKILL.md` | `strix/skills/vulnerabilities/information_disclosure.md` |
| `.claude/skills/race-conditions/SKILL.md` | `strix/skills/vulnerabilities/race_conditions.md` |
| `.claude/skills/weak-password-detection/SKILL.md` | `strix/skills/vulnerabilities/weak_password_detection.md` |
| `.claude/skills/counterevidence/SKILL.md` | `strix/skills/analysis/counterevidence.md` |
| `.claude/skills/severity-calibration/SKILL.md` | `strix/skills/analysis/severity_calibration.md` |

## 3. How these were vetted (6 Dec 2026)

- Scan for hidden and direction-control characters (the `CLAUDE.md` check): nothing found in any of the 14 files.
- Scan for commands that download and run code, key and credential access, hidden instructions, and over-wide tool permissions: only security advice and code examples, no instructions aimed at the agent.
- These skills are reference text for agents. They are read, never run. Nothing from either project is executed by NutriTale.

To update a skill, copy the new file from the fork, check it again as above, and change the commit shown here.
