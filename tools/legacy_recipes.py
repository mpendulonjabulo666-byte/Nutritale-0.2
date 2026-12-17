#!/usr/bin/env python3
"""Read the legacy NutriTale recipe files and print them as JSON (job DB-4).

The PHP files are parsed as text. Nothing in them is executed, and they are
opened read-only. Standard library only, Python 3.9 or newer.

Usage:
    python3 -I tools/legacy_recipes.py /path/to/nutritale/data > recipes.json

Exit codes: 0 done, 2 bad input.
"""

import json
import re
import sys
from pathlib import Path

TOKEN = re.compile(
    r"""\s+|//[^\n]*|\#[^\n]*|/\*.*?\*/|"""
    r"""('(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|-?\d+(?:\.\d+)?|=>|\[|\]|,|;|\w+|.)""",
    re.DOTALL,
)


def parse_returned_array(text):
    """Return the value of the first `return [ ... ]` literal in PHP source."""
    found = re.search(r"return\s*\[", text)
    if not found:
        raise ValueError("no 'return [' found")
    tokens = (m.group(1) for m in TOKEN.finditer(text, found.end() - 1) if m.group(1))

    def value(token):
        if token == "[":
            items, keyed, key = [], {}, None
            for t in tokens:
                if t == "]":
                    if keyed and items:
                        raise ValueError("array mixes keyed and positional items")
                    return keyed if keyed else items
                if t == ",":
                    continue
                if t == "=>":
                    key = items.pop()
                    continue
                v = value(t)
                if key is None:
                    items.append(v)
                else:
                    keyed[key], key = v, None
            raise ValueError("unclosed array")
        if token[0] in "'\"":
            return re.sub(r"""\\([\\'"])""", r"\1", token[1:-1])
        if re.fullmatch(r"-?\d+(\.\d+)?", token):
            return float(token) if "." in token else int(token)
        if token in ("null", "true", "false"):
            return {"null": None, "true": True, "false": False}[token]
        raise ValueError("unexpected token %r" % token)

    return value(next(tokens))


def ingredient(line):
    """Seed rows are lists; draft rows are 'Name|quantity|unit|display|category'."""
    parts = line.split("|") if isinstance(line, str) else line
    if len(parts) != 5:
        raise ValueError("ingredient needs 5 parts: %r" % (line,))
    name, quantity, unit, display, category = parts
    return {"name": name, "quantity": float(quantity), "unit": unit, "display": display, "category": category}


def read_recipes(data_dir):
    files = [data_dir / "seed_recipes.php"] + sorted((data_dir / "draft_recipes").glob("batch*.php"))
    recipes = []
    for path in files:
        for recipe in parse_returned_array(path.read_text(encoding="utf-8")):
            recipe["ingredients"] = [ingredient(i) for i in recipe.get("ingredients", [])]
            recipe["file"] = path.relative_to(data_dir).as_posix()
            recipes.append(recipe)
    return recipes


def main(argv):
    if len(argv) != 2:
        print("usage: legacy_recipes.py /path/to/nutritale/data", file=sys.stderr)
        return 2
    try:
        recipes = read_recipes(Path(argv[1]))
    except (OSError, ValueError) as error:
        print("error: %s" % error, file=sys.stderr)
        return 2
    json.dump(recipes, sys.stdout, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
