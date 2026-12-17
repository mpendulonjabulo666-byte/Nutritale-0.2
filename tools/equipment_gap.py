#!/usr/bin/env python3
"""List equipment that recipe steps need but the equipment list lacks.

Looks for words in the steps only, so implied tools (a can opener) are missed.
It adds nothing to any list. Standard library only, Python 3.9 or newer.

Usage: python3 -I tools/equipment_gap.py recipes.json [...]
       each file is a JSON list of objects with "id" and "steps".
"""

import json
import re
import sys

# Needed items that are NOT in the owner's 30, with the words that show a need.
GAPS = {
    "Fridge": r"fridge|refrigerat|chill(ed)? (for|until|in)",
    "Freezer": r"freez",
    "Masher (or fork)": r"\bmash(ed|ing)?\b",
    "Airtight container or jar": r"airtight|\bcontainers?\b|\bjars?\b",
    "Drinking glasses": r"\bglass(es)?\b",
    "Kitchen paper": r"paper towel|kitchen paper|\btowels?\b",
    "Baking paper": r"baking paper|parchment",
    "Plates": r"\bplates?\b",
    "Toaster (a pan may do)": r"toaster|\btoast (the )?(bread|sourdough|slices|pitas?)",
    "Foil": r"\bfoil\b",
    "Wire rack": r"\brack\b",
    "Griddle pan": r"griddle",
    "Peeler": r"\bpeeler\b",
    "Spiraliser": r"spirali[sz]",
    "Rolling pin": r"roll(ed)? (out|the dough)",
    "Fork": r"\bforks?\b",
    "Straw": r"\bstraws?\b",
    "Muffin tin or mould": r"muffin|\bmoulds?\b|\bloaf (tin|pan)",
    "Cling film": r"cling ?(film|wrap)",
    "Kettle": r"\bkettle\b",
    "Thermometer": r"thermometer",
    "Ladle": r"\bladle\b",
    "Wok (or large pan)": r"\bwok\b",
}


def gaps(recipes):
    """Return {item: sorted recipe ids} for items with at least one recipe."""
    found = {}
    for name, pattern in GAPS.items():
        ids = sorted({r["id"] for r in recipes if any(re.search(pattern, s, re.I) for s in r["steps"])})
        if ids:
            found[name] = ids
    return found


def main(argv):
    if len(argv) < 2:
        print("usage: equipment_gap.py recipes.json [...]", file=sys.stderr)
        return 2
    recipes = []
    for path in argv[1:]:
        with open(path, encoding="utf-8") as handle:
            recipes += json.load(handle)
    found = gaps(recipes)
    print("recipes checked: %d" % len(recipes))
    for name, ids in sorted(found.items(), key=lambda item: -len(item[1])):
        print("%s: %d" % (name, len(ids)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
