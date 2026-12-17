"""The only way to add an ingredient (owner, 17 Dec 2026). Recipes cannot.

    python3 tools/catalogue_step.py --catalogue catalogue.json new-entries.json [--write]

Each entry must state its category, vegetarian, vegan and allergens
{contains, complete} explicitly. Nothing is guessed. Dry run unless --write,
which appends to apps/api/src/db/catalogueAdditions.json and adds the tags,
unverified, to ingredientAllergens.json.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import recipe_validator as v  # noqa: E402

FIELDS = {"id", "names", "category", "aliases", "vegetarian", "vegan", "allergens"}
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "apps", "api", "src", "db")


def terms(entry):
    return {v.core(t) for t in list(entry["names"].values()) + [a["term"] for a in entry.get("aliases", [])]}


def problems(entry, catalogue):
    if not isinstance(entry, dict) or set(entry) != FIELDS:
        return ["needs exactly: %s" % ", ".join(sorted(FIELDS))]
    found = []
    tag = entry["allergens"]
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", str(entry["id"])):
        found.append("bad id")
    if entry["category"] not in v.CATEGORIES:
        found.append("unknown category")
    if not isinstance(entry["names"], dict) or not isinstance(entry["names"].get("*"), str):
        return found + ["names needs a '*' name"]
    if not all(isinstance(entry[f], bool) for f in ("vegetarian", "vegan")):
        return found + ["vegetarian and vegan must be true or false"]
    if entry["vegan"] and not entry["vegetarian"]:
        found.append("vegan but not vegetarian")
    words = " ".join([entry["id"]] + list(entry["names"].values())).lower()
    animal = entry["category"] in ("Meat", "Seafood") or (
        "stock" not in words and "mushroom" not in words and (v.MEAT_WORDS.search(words) or v.FISH_WORDS.search(words)))
    if animal and entry["vegetarian"]:
        found.append("meat or fish flagged vegetarian")
    if (not isinstance(tag, dict) or set(tag) != {"contains", "complete"} or not isinstance(tag["complete"], bool)
            or not isinstance(tag["contains"], list) or not set(tag["contains"]) <= v.ALLERGENS):
        found.append("allergens must be {contains: canonical ids, complete: true or false}")
    elif entry["vegan"] and set(tag["contains"]) & {"milk", "eggs", "fish", "crustaceans", "molluscs"}:
        found.append("vegan but contains an animal allergen")
    for other in catalogue:
        if entry["id"] == other["id"] or terms(entry) & terms(other):
            found.append("duplicates %s" % other["id"])
            break
    return found


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("entries")
    parser.add_argument("--catalogue", required=True)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)
    catalogue = v.load(args.catalogue)
    entries = v.load(args.entries)
    bad = []
    for entry in entries:
        found = problems(entry, catalogue)
        if found:
            bad.append((entry.get("id"), found))
        else:
            catalogue.append(entry)
    print("%s: %d entries, %d refused" % ("WRITE" if args.write else "DRY RUN", len(entries), len(bad)))
    for name, found in bad:
        print("  %s: %s" % (name, "; ".join(found)))
    if bad:
        return 1
    if args.write:
        additions_path = os.path.join(DB, "catalogueAdditions.json")
        tags_path = os.path.join(DB, "ingredientAllergens.json")
        additions, tag_file = v.load(additions_path), v.load(tags_path)
        for entry in entries:
            additions.append({k: entry[k] for k in ("id", "names", "category", "aliases", "vegetarian", "vegan")})
            tag_file["tags"][entry["id"]] = entry["allergens"]
        for path, data in ((additions_path, additions), (tags_path, tag_file)):
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False, indent=1)
                handle.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
