#!/usr/bin/env python3
"""Compare the "common allergen" definition in fetched regulation texts.

Reads text files made by tools/pdf_text.py, finds the definition
'"common allergen" means ...', splits it into groups and writes a short
report (40 lines or fewer) with each source's URL, date and sha256 from
the manifest written by tools/fetch_source.py.

The report only shows what the texts say. It never decides an allergen
list: the owner confirms a list before it enters any data (owner's rule,
14 Dec 2026).

Standard library only, Python 3.9+.

Usage:
    python3 -I tools/allergen_compare.py --sources tools/out/sources \
        --plan-groups "8 or 9" --report .agent-reports/allergen-source-check.md \
        gn2986-2023 gn3287-2023 gn3320-2023
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

DEFINITION = re.compile(
    r"[“\"]\s*common\s*allergen\s*[”\"]\s*means\s*(?P<body>.+?);\s*[“\"]", re.I | re.S
)
TAIL = re.compile(
    r"\s*as well as ingredients derived from these foodstuffs.*?(?P<incl>and includes\s+(?P<extra>[a-z ]+))?\s*$",
    re.I,
)


def flatten(text: str) -> str:
    return " ".join(text.split())


def find_definition(text: str) -> Optional[str]:
    match = DEFINITION.search(flatten(text))
    return match.group("body").strip() if match else None


def split_groups(definition: str) -> Dict[str, List[str]]:
    """Split 'a, b, c and any d as well as ... and includes e' into groups."""
    head, extras = definition, []
    tail = TAIL.search(definition)
    if tail:
        head = definition[: tail.start()]
        if tail.group("extra"):
            extras = [tail.group("extra").strip()]
    # Commas separate groups; only the last item is split on "and" ("tree nuts
    # and any significant cereals"), so a joined group such as "crustaceans and
    # molluscs" in the middle of the list stays one group.
    parts = [p for p in re.split(r"\s*,\s*", head) if p.strip()]
    if parts:
        parts = parts[:-1] + re.split(r"\s+and\s+(?:any\s+)?", parts[-1])
    groups = [re.sub(r"\s+", " ", p).strip(" ,") for p in parts if p.strip(" ,")]
    return {"groups": groups, "also_included": extras}


def load_manifest(sources: Path) -> Dict[str, dict]:
    manifest = sources / "manifest.json"
    if not manifest.exists():
        return {}
    return {r["name"]: r for r in json.loads(manifest.read_text(encoding="utf-8"))}


def build_report(results: List[dict], plan_groups: str, manifest: Dict[str, dict]) -> List[str]:
    lines = [
        "# Allergen source check (South African labelling regulations)",
        "Made by tools/allergen_compare.py. It shows what the texts say; it decides nothing.",
        "",
        "## Sources",
    ]
    for r in results:
        rec = manifest.get(r["name"] + ".pdf", {})
        lines.append(
            f"- {r['name']}: {rec.get('url', 'URL not in manifest')} | fetched {rec.get('fetched_at_utc', '?')} "
            f"| sha256 {str(rec.get('sha256', '?'))[:16]}"
        )
    lines += ["", "## 'common allergen' definition"]
    for r in results:
        if r["groups"] is None:
            lines.append(f"- {r['name']}: definition NOT FOUND")
            continue
        extra = f" + also included: {', '.join(r['also_included'])}" if r["also_included"] else ""
        lines.append(f"- {r['name']}: {len(r['groups'])} groups: {'; '.join(r['groups'])}{extra}")
    found = [r for r in results if r["groups"] is not None]
    same = len({tuple(r["groups"]) + tuple(r["also_included"]) for r in found}) <= 1
    lines += [
        "",
        "## Comparison",
        f"- Plan says: {plan_groups} groups (UNVERIFIED).",
        f"- All texts give the same list: {'yes' if same and found else 'no'}.",
        "- Owner confirms before any list enters the data.",
    ]
    if len(lines) > 40:
        raise RuntimeError(f"report has {len(lines)} lines, limit is 40")
    return lines


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Compare common-allergen definitions.")
    parser.add_argument("--sources", required=True, type=Path)
    parser.add_argument("--plan-groups", required=True)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("names", nargs="+", help="base names of <name>.txt files in --sources")
    args = parser.parse_args(argv)
    results = []
    for name in args.names:
        path = args.sources / f"{name}.txt"
        if not path.exists():
            print(f"allergen_compare: missing {path}", file=sys.stderr)
            return 2
        definition = find_definition(path.read_text(encoding="utf-8", errors="replace"))
        parts = split_groups(definition) if definition else {"groups": None, "also_included": []}
        results.append({"name": name, **parts})
    lines = build_report(results, args.plan_groups, load_manifest(args.sources))
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
