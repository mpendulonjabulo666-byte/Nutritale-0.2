#!/usr/bin/env python3
"""Check drafted recipes before they may be loaded into the test database.

A pass means "script-checked". It never means verified: a person still has to
judge taste, safety, health and allergens. Needs pandas and jsonschema
(tools/requirements.txt). No network and no database.

Usage:
    .venv/bin/python tools/recipe_validator.py --catalogue catalogue.json
        [--tags ingredientAllergens.json] [--existing recipes.json ...]
        --out checked.json batch.json [batch.json ...]

A batch file is {"recipes": [...], "newIngredients": [...]}.
Exit codes: 0 all passed, 1 some recipes failed, 2 bad input.
"""

import argparse
import difflib
import json
import re
import sys

import jsonschema
import pandas as pd

UNITS = {"g": ("g", 1), "kg": ("g", 1000), "ml": ("ml", 1), "l": ("ml", 1000), "tsp": ("ml", 5), "tbsp": ("ml", 15),
         "piece": ("count", 1), "clove": ("count", 1), "leaf": ("count", 1), "slice": ("count", 1),
         "sprig": ("count", 1), "stick": ("count", 1), "bunch": ("count", 1), "pinch": ("ml", 0.3), "to-taste": ("none", 0)}
CATEGORIES = ["Herbs", "Produce", "Grains", "Baking", "Meat", "Seafood", "Tins", "Dairy and eggs", "Pantry", "Legumes", "Drinks"]
TO_TASTE = {"salt", "black-pepper", "water", "ice", "chilli-flakes", "hot-sauce", "lemon-juice", "lime-juice"}
SPICES = {"black-pepper", "cumin", "cinnamon", "paprika", "smoked-paprika", "turmeric", "curry-powder",
          "cape-malay-curry-powder", "durban-curry-masala", "chilli-powder", "chilli-flakes", "garlic-powder",
          "onion-powder", "dried-oregano", "dried-dill", "bicarbonate-of-soda", "baking-powder", "instant-yeast"}
OILS = {"olive-oil", "vegetable-oil", "sesame-oil"}
# Share of each that counts as added sugar (by weight or volume). Rough on purpose.
SUGARS = {"white-sugar": 1, "caster-sugar": 1, "icing-sugar": 1, "brown-sugar": 1, "honey": 1, "maple-syrup": 1,
          "agave-syrup": 1, "apricot-jam": 0.6, "caramel-treat": 0.55, "peppermint-crisp": 0.6, "chutney": 0.4,
          "sweet-chilli-sauce": 0.4, "tennis-biscuits": 0.3}
PROCESSED = re.compile(r"boerewors|biltong|droewors|bacon|sausage|salami|polony|\bham\b|vienna|russian|chorizo|pepperoni")
TAKEAWAY = re.compile(r"\b(burgers?|pizzas?|nuggets?|kota|gatsby|bunny chow|fried chicken|chips|hot ?dogs?|doner|shawarma)\b", re.I)
DEEP_FRY = re.compile(r"deep[- ]?fr(y|ied|ying)", re.I)
RISKY = re.compile(r"^(chicken|turkey|pork)|mince")
COOKED = re.compile(r"cooked through|no (longer )?pink|75 ?(°|degrees)? ?c|juices run clear", re.I)
ANIMAL_CATEGORIES = {"Meat", "Seafood"}
NOT_VEGAN = {"eggs", "egg-white", "milk", "butter", "buttermilk", "amasi", "plain-yoghurt", "greek-yoghurt", "cream",
             "cheddar", "cottage-cheese", "cream-cheese", "feta", "parmesan", "mozzarella", "halloumi", "honey",
             "caramel-treat", "mayonnaise"}
MEAT_IN_PANTRY = {"beef-stock"}

RECIPE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["id", "title", "description", "mealType", "cuisine", "difficulty", "cookTimeMinutes", "servings",
                 "dietTags", "equipment", "ingredients", "steps"],
    "properties": {
        "id": {"type": "string", "pattern": "^[a-z0-9]+(-[a-z0-9]+)*$"},
        "title": {"type": "string", "minLength": 4, "maxLength": 80},
        "description": {"type": "string", "minLength": 10, "maxLength": 240},
        "mealType": {"enum": ["breakfast", "lunch", "dinner", "snack", "dessert", "drink"]},
        "cuisine": {"type": "string", "minLength": 3},
        "difficulty": {"enum": ["easy", "medium", "hard"]},
        "cookTimeMinutes": {"type": "integer", "minimum": 0, "maximum": 480},
        "servings": {"type": "integer", "minimum": 1, "maximum": 12},
        "dietTags": {"type": "array", "items": {"enum": ["vegetarian", "vegan"]}, "uniqueItems": True},
        "equipment": {"type": "array", "items": {"type": "string"}, "uniqueItems": True},
        "ingredients": {"type": "array", "minItems": 2, "maxItems": 20, "items": {
            "type": "object", "additionalProperties": False,
            "required": ["ingredientId", "name", "quantity", "unit", "original"],
            "properties": {"ingredientId": {"type": "string"}, "name": {"type": "string", "minLength": 2},
                           "quantity": {"type": ["number", "null"]}, "unit": {"type": "string"},
                           "original": {"type": "string", "minLength": 1}}}},
        "steps": {"type": "array", "minItems": 2, "maxItems": 14, "items": {"type": "string", "minLength": 12}},
    },
}


def key(text):
    """Comparison key: lower case, letters and digits, last plural s folded."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return " ".join(w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words)


def terms(entry):
    return [key(t) for t in list(entry["names"].values()) + [a["term"] for a in entry.get("aliases", [])]]


def new_ingredient_problems(entry, catalogue):
    """A new ingredient may not repeat, or look almost like, one we have."""
    if set(entry) != {"id", "names", "category", "aliases"} or "*" not in entry.get("names", {}):
        return ["needs exactly id, names (with '*'), category, aliases"]
    if entry["category"] not in CATEGORIES:
        return ["unknown category"]
    problems = []
    for other in catalogue.values():
        if entry["id"] == other["id"] or set(terms(entry)) & set(terms(other)):
            problems.append("duplicates %s" % other["id"])
        elif any(difflib.SequenceMatcher(None, a, b).ratio() >= 0.9 for a in terms(entry) for b in terms(other)):
            problems.append("near-duplicate of %s" % other["id"])
    return problems


def per_serving_limit(ingredient_id, category, kind):
    if kind == "count":
        return 10
    if ingredient_id == "salt":
        return 3
    if ingredient_id in SPICES:
        return 12
    if ingredient_id in OILS:
        return 30
    if ingredient_id in SUGARS:
        return 40
    return {"Meat": 350, "Seafood": 350, "Grains": 200, "Drinks": 500, "Produce": 500}.get(category, 400)


def recipe_problems(recipe, catalogue, equipment):
    error = jsonschema.exceptions.best_match(jsonschema.Draft202012Validator(RECIPE_SCHEMA).iter_errors(recipe))
    if error:
        return ["shape: %s at %s" % (error.message[:80], "/".join(map(str, error.path)))]
    problems = []
    unknown = [i["ingredientId"] for i in recipe["ingredients"] if i["ingredientId"] not in catalogue]
    if unknown:
        problems.append("unknown ingredient id: %s" % ", ".join(unknown))
    missing = [e for e in recipe["equipment"] if equipment and e not in equipment]
    if missing:
        problems.append("equipment not in the list: %s" % ", ".join(missing))

    rows = []
    for line in recipe["ingredients"]:
        ident, unit, quantity = line["ingredientId"], line["unit"], line["quantity"]
        if unit not in UNITS:
            problems.append("non-metric unit '%s' (%s)" % (unit, ident))
            continue
        kind, factor = UNITS[unit]
        if kind == "none":
            if ident not in TO_TASTE:
                problems.append("'to taste' not allowed for %s" % ident)
            continue
        if quantity is None or quantity <= 0:
            problems.append("no amount for %s" % ident)
            continue
        rows.append({"id": ident, "kind": kind, "category": catalogue.get(ident, {}).get("category", ""),
                     "amount": quantity * factor / recipe["servings"]})
    table = pd.DataFrame(rows, columns=["id", "kind", "category", "amount"])
    for row in table.groupby(["id", "kind", "category"], as_index=False)["amount"].sum().itertuples():
        if row.amount > per_serving_limit(row.id, row.category, row.kind):
            problems.append("implausible: %.0f %s of %s per serving" % (row.amount, row.kind, row.id))

    ids = [i["ingredientId"] for i in recipe["ingredients"]]
    text = " ".join(recipe["steps"] + [i["original"] + " " + i["name"] for i in recipe["ingredients"]] + [recipe["title"]])
    if DEEP_FRY.search(text):
        problems.append("healthy-only: deep-fried")
    if TAKEAWAY.search(recipe["title"]):
        problems.append("healthy-only: takeaway-style dish")
    sugar = float(sum(r.amount * SUGARS[r.id] for r in table.itertuples() if r.id in SUGARS and r.kind != "count"))
    limit = 12 if recipe["mealType"] in ("dessert", "snack", "drink") else 20
    if sugar > limit:
        problems.append("healthy-only: %.0f g added sugar per serving (limit %d)" % (sugar, limit))
    processed = float(sum(r.amount for r in table.itertuples() if PROCESSED.search(r.id) and r.kind != "count"))
    if processed > 40 or (PROCESSED.search(recipe["title"].lower()) and processed > 25):
        problems.append("healthy-only: processed-meat-centred")

    animal = [i for i in ids if catalogue.get(i, {}).get("category") in ANIMAL_CATEGORIES or i in MEAT_IN_PANTRY]
    if recipe["dietTags"] and animal:
        problems.append("diet tag clashes with %s" % ", ".join(animal))
    if "vegan" in recipe["dietTags"] and NOT_VEGAN & set(ids):
        problems.append("vegan tag clashes with %s" % ", ".join(sorted(NOT_VEGAN & set(ids))))
    if any(RISKY.search(i) and catalogue.get(i, {}).get("category") == "Meat" for i in ids):
        if not COOKED.search(" ".join(recipe["steps"])):
            problems.append("food safety: poultry, pork or mince without a 'cooked through' check")
    return problems


def duplicate_of(recipe, seen):
    title = key(recipe.get("title", ""))
    words = set(title.split())
    ignore = {"salt", "black-pepper", "water", "olive-oil", "vegetable-oil"}
    ids = {i.get("ingredientId") for i in recipe.get("ingredients", [])} - ignore
    for other in seen:
        if recipe.get("id") == other["id"]:
            return "same id as %s" % other["id"]
        if title == other["key"]:
            return "same title as %s" % other["id"]
        union = words | other["words"]
        if difflib.SequenceMatcher(None, title, other["key"]).ratio() >= 0.88 or len(words & other["words"]) / len(union or {1}) >= 0.8:
            return "near-duplicate title of %s" % other["id"]
        if len(ids) >= 5 and len(ids & other["ids"]) / len(ids | other["ids"]) >= 0.85:
            return "near-duplicate ingredients of %s" % other["id"]
    return None


def seen_entry(recipe):
    title = key(recipe["title"])
    ignore = {"salt", "black-pepper", "water", "olive-oil", "vegetable-oil"}
    ids = {i.get("ingredientId") for i in recipe["ingredients"]} - ignore - {None}
    return {"id": recipe["id"], "key": title, "words": set(title.split()), "ids": ids}


def compute_allergens(recipe, tags):
    """Union of the ingredient tags. None (unknown) if any ingredient is untagged
    or nothing was found: an empty result is never read as 'safe'."""
    found, unknown = set(), []
    for line in recipe["ingredients"]:
        tag = tags.get(line["ingredientId"])
        if tag is None:
            unknown.append(line["ingredientId"])
        else:
            found.update(tag)
    allergens = None if unknown or not found else sorted(found)
    return allergens, {"contains": sorted(found), "unknownFrom": sorted(set(unknown))}


def check(batches, catalogue_list, tags, existing, equipment):
    catalogue = {e["id"]: e for e in catalogue_list}
    new, rejected_new = [], []
    for batch in batches:
        for entry in batch.get("newIngredients", []):
            problems = new_ingredient_problems(entry, catalogue)
            if problems:
                rejected_new.append({"id": entry.get("id"), "problems": problems})
            else:
                catalogue[entry["id"]] = entry
                new.append(entry)
    seen = [seen_entry(r) for r in existing]
    passed, failed = [], []
    for batch in batches:
        for recipe in batch.get("recipes", []):
            problems = recipe_problems(recipe, catalogue, equipment)
            clash = duplicate_of(recipe, seen) if not problems else None
            if clash:
                problems.append(clash)
            if problems:
                failed.append({"id": recipe.get("id"), "problems": problems})
                continue
            seen.append(seen_entry(recipe))
            allergens, draft = compute_allergens(recipe, tags)
            passed.append(dict(recipe, allergens=allergens, allergenDraft=draft, status="script-checked"))
    used = {i["ingredientId"] for r in passed for i in r["ingredients"]}
    return {"passed": passed, "failed": failed, "newIngredients": [e for e in new if e["id"] in used],
            "rejectedIngredients": rejected_new}


def load(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--catalogue", required=True)
    parser.add_argument("--tags")
    parser.add_argument("--equipment")
    parser.add_argument("--existing", nargs="*", default=[])
    parser.add_argument("--out", required=True)
    parser.add_argument("batches", nargs="+")
    args = parser.parse_args(argv[1:])
    try:
        batches = [load(p) for p in args.batches]
        result = check(batches, load(args.catalogue), load(args.tags)["tags"] if args.tags else {},
                       [r for p in args.existing for r in load(p)],
                       set(load(args.equipment)) if args.equipment else set())
    except (OSError, ValueError, KeyError, TypeError) as error:
        print("error: %s: %s" % (type(error).__name__, error), file=sys.stderr)
        return 2
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=1)
    print("script-checked: %d | failed: %d | new ingredients: %d | rejected ingredients: %d" % (
        len(result["passed"]), len(result["failed"]), len(result["newIngredients"]), len(result["rejectedIngredients"])))
    if result["failed"]:
        reasons = pd.Series([re.split(r"[:(]| of | with ", p)[0].strip() for f in result["failed"] for p in f["problems"]])
        for reason, count in reasons.value_counts().items():
            print("  %s: %d" % (reason, count))
    return 1 if result["failed"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
