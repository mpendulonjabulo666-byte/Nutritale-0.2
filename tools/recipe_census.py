#!/usr/bin/env python3
"""Recipe census (T1 in docs/PYTHON_TOOLING_PLAN.md).

Counts the recipes in the open recipe repositories, finds duplicates across
them, flags non-metric units, missing allergen information and outside
sources, and counts distinct image files by content.

Standard library only. Runs on Python 3.9 or newer. No network, no AI calls.
Inputs are opened read-only. The script never runs git or any other program
inside the cloned repositories: it reads the commit from the .git files.

Usage:
    python3 -I tools/recipe_census.py --sources tools/recipe_sources.json \
        --clones /path/to/clones --out tools/out \
        --report .agent-reports/recipe-census.md --date 2026-12-14

Exit codes: 0 done, 2 bad input (missing clone, wrong commit, bad config).
"""

import argparse
import csv
import difflib
import hashlib
import json
import re
import statistics
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"}
SKIP_DIRS = {".git", "node_modules"}
NEAR_DUPLICATE_RATIO = 0.90
MAX_REPORT_LINES = 40
EXAMPLES_PER_FLAG = 3

# Units that are not metric. Spoons (tbsp, tsp) are left out on purpose: they
# are used in metric countries too, South Africa included.
NON_METRIC = re.compile(
    r"\b(cups?|oz|ounces?|lbs?|pounds?|pints?|quarts?|gallons?|inch(es)?|"
    r"sticks? of butter|fl\.?\s?oz)\b"
    r"|\d\s*°\s*f\b|\bdegrees?\s+f(ahrenheit)?\b|\d+\s*f\b(?=[\s,.)])",
    re.IGNORECASE,
)
# Any sign that the recipe states allergens. The plan expects almost none to.
ALLERGEN_INFO = re.compile(
    r"allerg|gluten[- ]free|dairy[- ]free|nut[- ]free|egg[- ]free|"
    r"contains\s+(nuts|gluten|dairy|eggs?|soy|sesame|shellfish)",
    re.IGNORECASE,
)
# Phrases that say the recipe came from somewhere else.
SOURCE_PHRASE = re.compile(
    r"\b(adapted\s+from|inspired\s+by|taken\s+from|copied\s+from|courtesy\s+of|"
    r"originally\s+(from|by)|simplified\s+version\s+of|recipe\s+(is\s+)?from|"
    r"recipe\s+is\s+based\s+on|based\s+on\s+(a|the)\s+recipe|credits?\s+to|"
    r"source\s*:)",
    re.IGNORECASE,
)
# Level-2 headings that start a new section. Any other level-2 heading is a
# group inside the current section (foss.cooking oliver/pancakes.md uses
# "## Dry" under "## Ingredients").
SECTION_NAMES = (
    "ingredient", "direction", "method", "instruction", "step", "note",
    "equipment", "serv", "tip", "variation", "storage", "nutrition",
)
LINK = re.compile(r"https?://[^\s)\]>]+", re.IGNORECASE)
IMAGE_REF = re.compile(r"!\[[^\]]*\]\(([^)\s]+)")


class InputError(Exception):
    """Bad input: the script stops with exit code 2."""


# ---------------------------------------------------------------- git, read-only


def read_head_commit(repo: Path) -> str:
    """Return the commit HEAD points at, reading .git files only."""
    git_dir = repo / ".git"
    head_file = git_dir / "HEAD"
    if not head_file.is_file():
        raise InputError(f"{repo}: not a git clone (no .git/HEAD)")
    head = head_file.read_text(encoding="utf-8").strip()
    if not head.startswith("ref:"):
        return head  # detached HEAD holds the hash itself
    ref = head[4:].strip()
    loose = git_dir / ref
    if loose.is_file():
        return loose.read_text(encoding="utf-8").strip()
    packed = git_dir / "packed-refs"
    if packed.is_file():
        for line in packed.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[1] == ref:
                return parts[0]
    raise InputError(f"{repo}: cannot resolve {ref}")


# ---------------------------------------------------------------- parsing


def split_front_matter(text: str) -> Tuple[Dict[str, str], str]:
    """Split '---' YAML front matter from the body. Simple key: value only."""
    lines = text.splitlines()
    meta: Dict[str, str] = {}
    if lines and lines[0].strip() == "---":
        for end in range(1, len(lines)):
            if lines[end].strip() == "---":
                for line in lines[1:end]:
                    if ":" in line and not line.startswith((" ", "\t", "-")):
                        key, value = line.split(":", 1)
                        meta[key.strip().lower()] = value.strip().strip("\"'")
                return meta, "\n".join(lines[end + 1 :])
    return meta, text


def parse_recipe(text: str) -> Optional[dict]:
    """Return the parts of one recipe, or None if the file is not a recipe."""
    meta, body = split_front_matter(text)
    section = ""
    ingredients: List[str] = []
    steps: List[str] = []
    for line in body.splitlines():
        heading = re.match(r"^(#{1,6})\s*(.+?)\s*#*\s*$", line)
        if heading:
            name = heading.group(2).lower()
            # Only a known section name starts a new section. Other headings
            # ("## Dry", "### Tomato sauce") are groups inside the current one.
            if len(heading.group(1)) <= 2 and name.startswith(SECTION_NAMES):
                section = name
            continue
        if section.startswith("ingredient") and re.match(r"^\s*[-*+]\s+\S", line):
            ingredients.append(re.sub(r"^\s*[-*+]\s+", "", line).strip())
        elif section.startswith(("direction", "method", "instruction", "step")) and re.match(
            r"^\s*\d+[.)]\s+\S", line
        ):
            steps.append(re.sub(r"^\s*\d+[.)]\s+", "", line).strip())
    if not ingredients:
        return None
    prose = [ln for ln in body.splitlines() if not IMAGE_REF.search(ln)]
    return {
        "title": meta.get("title", ""),
        "author": meta.get("author", ""),
        "body": body,
        "words": len("\n".join(prose).split()),
        "ingredients": ingredients,
        "steps": steps,
    }


def normalise(text: str) -> str:
    """Lower case, letters and digits only, single spaces. Image lines dropped."""
    kept = [ln for ln in text.splitlines() if not IMAGE_REF.search(ln)]
    return " ".join(re.sub(r"[^a-z0-9]+", " ", "\n".join(kept).lower()).split())


def flags_for(recipe: dict) -> Dict[str, str]:
    """Return flag name -> short evidence for one recipe."""
    flags: Dict[str, str] = {}
    working = "\n".join(recipe["ingredients"] + recipe["steps"])
    unit = NON_METRIC.search(working)
    if unit:
        flags["non_metric_units"] = unit.group(0).strip()
    if not ALLERGEN_INFO.search(recipe["body"]):
        flags["no_allergen_info"] = "no allergen words"
    phrase = SOURCE_PHRASE.search(recipe["body"])
    if phrase:
        flags["outside_source_phrase"] = phrase.group(0).strip()
    for link in LINK.findall(recipe["body"]):
        if Path(link.split("?")[0]).suffix.lower() not in IMAGE_EXTENSIONS:
            flags["outside_link"] = link[:60]
            break
    return flags


# ---------------------------------------------------------------- walking


def walk_files(root: Path):
    """Yield files under root in a fixed order, skipping .git and node_modules."""
    for path in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        if path.is_file():
            yield path


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_sources(path: Path) -> List[dict]:
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
        repos = config["repos"]
        for repo in repos:
            for key in ("name", "url", "commit", "content"):
                if not isinstance(repo.get(key), str) or not repo[key]:
                    raise InputError(f"{path}: repo entry missing '{key}'")
        return repos
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise InputError(f"{path}: cannot read sources ({error})") from error


# ---------------------------------------------------------------- duplicates


class UnionFind:
    def __init__(self, size: int) -> None:
        self.parent = list(range(size))

    def find(self, item: int) -> int:
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def title_key(record: dict) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", record["title"].lower()).split())


def find_groups(records: List[dict]) -> Tuple[UnionFind, int, int]:
    """Join exact and near duplicates. Returns the groups and the pair counts.

    Near duplicates are only looked for among recipes that share a file name
    or a title (comparing every pair would be slow). Copies renamed to a new
    title and file name are not found.
    """
    groups = UnionFind(len(records))
    by_text: Dict[str, int] = {}
    for index, record in enumerate(records):
        first = by_text.setdefault(record["text_hash"], index)
        groups.union(first, index)
    exact_pairs = len(records) - len(by_text)

    blocks: Dict[str, List[int]] = {}
    for index, record in enumerate(records):
        for key in ("file:" + record["stem"], "title:" + title_key(record)):
            if key not in ("file:", "title:"):
                blocks.setdefault(key, []).append(index)
    near_pairs = 0
    seen = set()
    for members in blocks.values():
        for i, a in enumerate(members):
            for b in members[i + 1 :]:
                pair = (a, b)
                if pair in seen or records[a]["text_hash"] == records[b]["text_hash"]:
                    continue
                seen.add(pair)
                matcher = difflib.SequenceMatcher(None, records[a]["norm"], records[b]["norm"])
                if matcher.quick_ratio() >= NEAR_DUPLICATE_RATIO and matcher.ratio() >= NEAR_DUPLICATE_RATIO:
                    groups.union(a, b)
                    near_pairs += 1
    return groups, exact_pairs, near_pairs


# ---------------------------------------------------------------- main work


def census(repos: List[dict], clones: Path) -> dict:
    records: List[dict] = []
    not_recipes: Dict[str, int] = {}
    images_all: Dict[str, str] = {}  # sha -> first "repo/path"
    image_files = 0
    referenced: Dict[str, set] = {}
    unresolved_refs = 0

    for repo in repos:
        root = clones / repo["name"]
        if not root.is_dir():
            raise InputError(f"missing clone: {root}")
        head = read_head_commit(root)
        if head != repo["commit"]:
            raise InputError(f"{repo['name']}: clone is at {head}, expected {repo['commit']}")
        content = root / repo["content"]
        if not content.is_dir():
            raise InputError(f"{repo['name']}: content folder {repo['content']} not found")

        by_basename: Dict[str, List[Path]] = {}
        for path in walk_files(root):
            if path.suffix.lower() in IMAGE_EXTENSIONS:
                image_files += 1
                sha = sha256_of(path)
                images_all.setdefault(sha, f"{repo['name']}/{path.relative_to(root)}")
                by_basename.setdefault(path.name, []).append(path)

        not_recipes[repo["name"]] = 0
        for path in walk_files(content):
            if path.suffix.lower() != ".md":
                continue
            recipe = parse_recipe(path.read_text(encoding="utf-8", errors="replace"))
            if recipe is None:
                not_recipes[repo["name"]] += 1
                continue
            norm = normalise(recipe["body"])
            record = {
                "repo": repo["name"],
                "path": str(path.relative_to(root)),
                "stem": path.stem.lower(),
                "title": recipe["title"],
                "author": recipe["author"] or (path.parent.name if path.parent != content else ""),
                "words": recipe["words"],
                "ingredients": len(recipe["ingredients"]),
                "steps": len(recipe["steps"]),
                "flags": flags_for(recipe),
                "norm": norm,
                "text_hash": hashlib.sha256(norm.encode("utf-8")).hexdigest(),
            }
            records.append(record)
            for ref in IMAGE_REF.findall(recipe["body"]):
                name = Path(ref.split("?")[0]).name
                matches = by_basename.get(name, [])
                if not matches:
                    unresolved_refs += 1
                for match in matches:
                    referenced.setdefault(sha256_of(match), set()).add(record["path"])

    groups, exact_pairs, near_pairs = find_groups(records)
    roots: Dict[int, int] = {}
    for index in range(len(records)):
        root_index = groups.find(index)
        roots.setdefault(root_index, len(roots) + 1)
        records[index]["group"] = roots[root_index]

    return {
        "records": records,
        "not_recipes": not_recipes,
        "exact_pairs": exact_pairs,
        "near_pairs": near_pairs,
        "distinct_recipes": len(roots),
        "image_files": image_files,
        "distinct_images": len(images_all),
        "distinct_referenced_images": len(referenced),
        "unresolved_image_refs": unresolved_refs,
    }


def write_csv(result: dict, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "recipes.csv"
    flag_names = ["non_metric_units", "no_allergen_info", "outside_source_phrase", "outside_link"]
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(
            ["repo", "path", "title", "author", "words", "ingredients", "steps", "group", "text_hash"]
            + flag_names
        )
        for r in result["records"]:
            writer.writerow(
                [r["repo"], r["path"], r["title"], r["author"], r["words"], r["ingredients"],
                 r["steps"], r["group"], r["text_hash"][:16]]
                + [r["flags"].get(name, "") for name in flag_names]
            )
    return target


def build_report(result: dict, repos: List[dict], report_date: str) -> List[str]:
    records = result["records"]
    lines = [
        f"# Recipe census (T1), {report_date}",
        "Made by tools/recipe_census.py (no AI calls). Full rows: tools/out/recipes.csv.",
        "",
        "## Sources (pinned)",
    ]
    for repo in repos:
        count = sum(1 for r in records if r["repo"] == repo["name"])
        lines.append(
            f"- {repo['name']} @ {repo['commit'][:12]}: {count} recipes, "
            f"{result['not_recipes'][repo['name']]} other .md skipped"
        )
    words = [r["words"] for r in records]
    groups: Dict[int, set] = {}
    for r in records:
        groups.setdefault(r["group"], set()).add(r["repo"])
    in_all = sum(1 for g in groups.values() if len(g) == len(repos))
    single = sum(1 for g in groups.values() if len(g) == 1)
    lines += [
        "",
        "## Totals",
        f"- Recipe files: {len(records)}. Distinct recipes after joining duplicates: {result['distinct_recipes']}.",
        f"- Exact duplicate files: {result['exact_pairs']}. Near-duplicate links (ratio >= {NEAR_DUPLICATE_RATIO}): {result['near_pairs']}.",
        f"- Distinct recipes found in every repo: {in_all}; in one repo only: {single}.",
        f"- Words per recipe file: median {statistics.median(words) if words else 0}, "
        f"min {min(words) if words else 0}, max {max(words) if words else 0}.",
        f"- Image files: {result['image_files']}; distinct by content: {result['distinct_images']}; "
        f"distinct and used by a recipe: {result['distinct_referenced_images']}; "
        f"recipe image links not found: {result['unresolved_image_refs']}.",
        "",
        "## Flags (recipe files / distinct recipes)",
    ]
    flag_names = ["non_metric_units", "no_allergen_info", "outside_source_phrase", "outside_link"]
    for name in flag_names:
        flagged = [r for r in records if name in r["flags"]]
        distinct = len({r["group"] for r in flagged})
        lines.append(f"- {name}: {len(flagged)} / {distinct}")
    lines += ["", f"## Examples (first {EXAMPLES_PER_FLAG} distinct recipes per flag)"]
    for name in ["outside_source_phrase", "outside_link", "non_metric_units"]:
        shown = set()
        for r in records:
            if name in r["flags"] and r["group"] not in shown and len(shown) < EXAMPLES_PER_FLAG:
                shown.add(r["group"])
                lines.append(f"- {name}: {r['repo']}/{r['path']}: \"{r['flags'][name]}\"")
    lines += [
        "",
        "Limits: keyword flags only; copies with no note are not found; near duplicates are",
        "only checked between files sharing a name or title. Nothing here judges health or safety.",
    ]
    if len(lines) > MAX_REPORT_LINES:
        raise RuntimeError(f"report has {len(lines)} lines, limit is {MAX_REPORT_LINES}")
    return lines


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sources", required=True, type=Path)
    parser.add_argument("--clones", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--date", required=True, help="YYYY-MM-DD, printed in the report header only")
    args = parser.parse_args(argv)

    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.date):
            raise InputError("--date must be YYYY-MM-DD")
        repos = load_sources(args.sources)
        result = census(repos, args.clones)
    except InputError as error:
        print(f"recipe_census: {error}", file=sys.stderr)
        return 2

    csv_path = write_csv(result, args.out)
    lines = build_report(result, repos, args.date)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"recipe_census: {len(result['records'])} recipe files, "
          f"{result['distinct_recipes']} distinct. Wrote {csv_path} and {args.report}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
