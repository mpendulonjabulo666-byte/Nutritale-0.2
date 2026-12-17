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
import math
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
PROCESSED = re.compile(r"boerewors|wors\b|biltong|droewors|bacon|sausage|salami|polony|\bham\b|vienna|russian|chorizo|pepperoni|frankfurter|pastrami|prosciutto|cabanossi|\bfrank\b")
TAKEAWAY = re.compile(r"\b(\w*burgers?|pizzas?|nuggets?|kotas?|gatsby|bunny chow|fried chicken|fries|chips|hot[- ]?dogs?|doner|shawarma)\b", re.I)
SWEET_TITLE = re.compile(r"\b(cakes?|puddings?|tarts?|cookies?|brownies?|doughnuts?|fudge|ice[- ]cream|cupcakes?|pies? à la mode|cheesecake)\b", re.I)
DEEP_FRY = re.compile(r"deep[- ]?(fr(y|ied|ying)|fat)|submerg\w* in (hot )?oil|\bin (plenty of|a pot of) hot oil|\d ?cm of (hot )?oil|fry\w*[^.]{0,40}submerged", re.I)
RISKY = re.compile(r"chicken|turkey|pork|duck|poultry|\bmince|-mince|drumstick|sausage|boerewors")
MEAT_WORDS = re.compile(r"chicken|turkey|pork|beef|lamb|duck|poultry|mince|venison|ostrich|drumstick|gelatin|lard|wors|biltong|sausage|bacon|salami|polony|\bham\b|chorizo|pepperoni|frankfurter|pastrami|prosciutto|cabanossi")
FISH_WORDS = re.compile(r"fish|hake|tuna|salmon|sardine|pilchard|anchov|snoek|prawn|shrimp|mussel|squid|calamari|crab|lobster|oyster")
NOT_METRIC_TEXT = re.compile(r"\d\s*(cups?|oz|ounces?|lbs?|pounds?|pints?|quarts?|inch(es)?)\b|\d\s*°?\s*F\b|fahrenheit", re.I)
# A doneness check must be a positive statement about the food, not an oven temperature.
COOKED = re.compile(r"\b(until|till|check)\b[^.]{0,60}(cooked through|no (longer )?pink|juices run clear)|reach\w*[^.]{0,20}\b75 ?(°|degrees)? ?c", re.I)
NEGATED = re.compile(r"\b(do not|don't|without|no need)\b", re.I)
ANIMAL_CATEGORIES = {"Meat", "Seafood"}
NOT_VEGAN = {"shortcrust-pastry", "tennis-biscuits", "peppermint-crisp", "eggs", "egg-white", "milk", "butter", "buttermilk", "amasi", "plain-yoghurt", "greek-yoghurt", "cream",
             "cheddar", "cottage-cheese", "cream-cheese", "feta", "parmesan", "mozzarella", "halloumi", "honey",
             "caramel-treat", "mayonnaise"}
MEAT_IN_PANTRY = {"beef-stock"}
# (word in the steps, ingredient ids that account for it)
STEP_WORDS = [
    (r"peanut butter|peanuts?\b|groundnuts?", r"peanut"),
    (r"(?<!peanut )\bbutter\b", r"^butter$|buttermilk|peanut-butter"),
    (r"\bmilk\b", r"milk|amasi"),
    (r"\bcream\b", r"cream|yoghurt|coconut"),
    (r"\byog(h)?urt\b", r"yoghurt"),
    (r"\bcheese\b|parmesan|feta|cheddar|mozzarella|halloumi", r"cheese|parmesan|feta|cheddar|mozzarella|halloumi"),
    (r"\beggs?\b", r"^egg|mayonnaise"),
    (r"almonds?|walnuts?|cashews?|pecans?|hazelnuts?|pistachios?", r"almond|walnut|cashew|pecan|hazelnut|pistachio"),
    (r"sesame|tahini", r"sesame|tahini"),
    (r"\bsoy\b|tofu|\bmiso\b|edamame|tempeh", r"soy|tofu|miso|edamame|tempeh|tamari"),
    (r"prawns?|shrimp|crab|lobster", r"prawn|shrimp|crab|lobster"),
    (r"\bfish\b|hake|tuna|salmon|sardines?|pilchards?|snoek|anchov\w+", r"fish|hake|tuna|salmon|sardine|pilchard|snoek|anchov"),
    (r"\bflour\b", r"flour|maize-meal"),
    (r"\bbread\b|\btoast\b|pasta|couscous|barley|\bwheat\b", r"bread|pita|wraps|rolls|pasta|couscous|barley|wheat|crackers"),
    (r"mustard", r"mustard"),
    (r"celery", r"celery"),
]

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
            "required": ["ingredientId", "quantity", "unit"],
            "properties": {"ingredientId": {"type": "string"}, "quantity": {"type": ["number", "null"]},
                           "unit": {"type": "string"}, "prep": {"type": "string", "maxLength": 60}}}},
        "steps": {"type": "array", "minItems": 2, "maxItems": 14, "items": {"type": "string", "minLength": 12}},
    },
}


def key(text):
    """Comparison key: lower case, letters and digits, last plural s folded."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return " ".join(w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words)


def terms(entry):
    return [key(t) for t in list(entry["names"].values()) + [a["term"] for a in entry.get("aliases", [])]]


SYNONYMS = {"groundnut": "peanut", "garbanzo": "chickpea", "scallion": "spring onion", "eggplant": "aubergine", "zucchini": "courgette", "cilantro": "coriander"}
FILLER = {"fresh", "raw", "fillet", "boneless", "skinless", "chopped", "sliced", "dried", "whole", "frozen", "quick", "easy", "simple", "healthy", "classic", "homemade"}


def core(term):
    words = [SYNONYMS.get(w, w) for w in key(term).split()]
    return " ".join(w for w in words if w not in FILLER - {"dried"})


def new_ingredient_problems(entry, catalogue):
    """A new ingredient may not repeat, or look almost like, one we have."""
    names = entry.get("names")
    if (set(entry) != {"id", "names", "category", "aliases"} or not isinstance(names, dict) or "*" not in names
            or not all(isinstance(n, str) for n in names.values()) or not isinstance(entry["id"], str)
            or not all(isinstance(a, dict) and isinstance(a.get("term"), str) for a in entry["aliases"])):
        return ["needs exactly id, names (with '*'), category, aliases"]
    if entry["category"] not in CATEGORIES:
        return ["unknown category"]
    problems = []
    words = " ".join([entry["id"]] + list(names.values())).lower()
    if "stock" not in words and ((MEAT_WORDS.search(words) and entry["category"] != "Meat")
                                 or (FISH_WORDS.search(words) and entry["category"] != "Seafood")):
        problems.append("meat or fish must be filed under Meat or Seafood")
    mine = {core(t) for t in list(names.values()) + [a["term"] for a in entry["aliases"]]}
    for other in catalogue.values():
        theirs = {core(t) for t in list(other["names"].values()) + [a["term"] for a in other.get("aliases", [])]}
        if entry["id"] == other["id"] or mine & theirs:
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
    missing = [e for e in recipe["equipment"] if e not in equipment]
    if missing:
        problems.append("equipment not in the list: %s" % ", ".join(missing))

    rows = []
    for line in recipe["ingredients"]:
        ident, unit, quantity = line["ingredientId"], line["unit"], line["quantity"]
        if unit not in UNITS:
            problems.append("non-metric unit '%s' (%s)" % (unit, ident))
            continue
        kind, factor = UNITS[unit]
        if quantity is not None and not math.isfinite(quantity):
            problems.append("amount is not a number for %s" % ident)
            continue
        if kind == "none":
            if quantity is not None:
                problems.append("'to taste' may not carry an amount (%s)" % ident)
            if ident not in TO_TASTE:
                problems.append("'to taste' not allowed for %s" % ident)
            continue
        if quantity is None or quantity <= 0:
            problems.append("no amount for %s" % ident)
            continue
        if quantity * factor < 0.25:
            problems.append("implausible: tiny amount of %s" % ident)
        if kind == "count" and (ident in SUGARS or PROCESSED.search(ident) or ident == "butter"):
            problems.append("give %s by weight or volume, not as a count" % ident)
        rows.append({"id": ident, "kind": kind, "category": catalogue.get(ident, {}).get("category", ""),
                     "amount": quantity * factor / recipe["servings"]})
    table = pd.DataFrame(rows, columns=["id", "kind", "category", "amount"])
    for row in table.groupby(["id", "kind", "category"], as_index=False)["amount"].sum().itertuples():
        if row.amount > per_serving_limit(row.id, row.category, row.kind):
            problems.append("implausible: %.0f %s of %s per serving" % (row.amount, row.kind, row.id))

    fat = float(sum(r.amount for r in table.itertuples() if (r.id in OILS or r.id == "butter") and r.kind != "count"))
    if fat > 40:
        problems.append("implausible: %.0f g or ml of fat per serving" % fat)

    ids = [i["ingredientId"] for i in recipe["ingredients"]]
    steps = " ".join(recipe["steps"])
    for pattern, backing in STEP_WORDS:
        found = re.search(pattern, steps, re.I)
        if found and not any(re.search(backing, i) for i in ids):
            problems.append("steps name '%s' with no matching ingredient" % found.group(0).lower())
    if NOT_METRIC_TEXT.search(steps + " " + recipe["description"]):
        problems.append("non-metric unit in the text")
    text = " ".join(recipe["steps"] + [recipe["title"]] + [i.get("prep", "") for i in recipe["ingredients"]])
    if DEEP_FRY.search(text):
        problems.append("healthy-only: deep-fried")
    if TAKEAWAY.search(recipe["title"]):
        problems.append("healthy-only: takeaway-style dish")
    sugar = float(sum(r.amount * SUGARS[r.id] for r in table.itertuples() if r.id in SUGARS and r.kind != "count"))
    sweet = bool(SWEET_TITLE.search(recipe["title"]))
    if sweet and recipe["mealType"] not in ("dessert", "snack", "breakfast"):
        problems.append("healthy-only: a sweet dish filed as %s" % recipe["mealType"])
    limit = 12 if sweet or recipe["mealType"] in ("dessert", "snack", "drink") else 20
    if sugar > limit:
        problems.append("healthy-only: %.0f g added sugar per serving (limit %d)" % (sugar, limit))
    processed = float(sum(r.amount for r in table.itertuples() if PROCESSED.search(r.id) and r.kind != "count"))
    if processed > 40 or (PROCESSED.search(recipe["title"].lower()) and processed > 25):
        problems.append("healthy-only: processed-meat-centred")

    def words(ident):
        return "%s %s" % (ident, " ".join(catalogue.get(ident, {}).get("names", {}).values()).lower())

    stock_free = [i for i in ids if "vegetable-stock" != i]
    animal = [i for i in stock_free if catalogue.get(i, {}).get("category") in ANIMAL_CATEGORIES
              or i in MEAT_IN_PANTRY or MEAT_WORDS.search(words(i)) or FISH_WORDS.search(words(i))]
    if recipe["dietTags"] and animal:
        problems.append("diet tag clashes with %s" % ", ".join(animal))
    if "vegan" in recipe["dietTags"] and NOT_VEGAN & set(ids):
        problems.append("vegan tag clashes with %s" % ", ".join(sorted(NOT_VEGAN & set(ids))))
    if any(RISKY.search(words(i)) and "stock" not in i and not PROCESSED.search("biltong droewors" if i in ("biltong", "droewors") else "")
           for i in ids):
        sentences = re.split(r"(?<=[.!?])\s+", steps)
        if not any(COOKED.search(t) and not NEGATED.search(t) for t in sentences):
            problems.append("food safety: poultry, pork or mince without a 'cooked through' check")
    return problems


def duplicate_of(recipe, seen):
    title = core(recipe.get("title", ""))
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
        overlap = len(ids & other["ids"]) / len(ids | other["ids"] or {1})
        if (len(ids) >= 2 and overlap == 1) or (len(ids) >= 5 and overlap >= 0.85):
            return "near-duplicate ingredients of %s" % other["id"]
    return None


def seen_entry(recipe):
    title = core(recipe["title"])
    ignore = {"salt", "black-pepper", "water", "olive-oil", "vegetable-oil"}
    ids = {i.get("ingredientId") for i in recipe["ingredients"]} - ignore - {None}
    return {"id": recipe["id"], "key": title, "words": set(title.split()), "ids": ids}


def check_tags(tags):
    for ident, tag in tags.items():
        if (not isinstance(tag, dict) or not isinstance(tag.get("complete"), bool)
                or not isinstance(tag.get("contains"), list) or not all(isinstance(x, str) for x in tag["contains"])):
            raise ValueError("bad allergen tag for %s" % ident)


def compute_allergens(recipe, tags):
    """Union of the draft ingredient tags. None (unknown) if any ingredient is
    untagged or only partly known, or if nothing was found: never read as safe."""
    found, unknown = set(), []
    for line in recipe["ingredients"]:
        tag = tags.get(line["ingredientId"])
        if tag:
            found.update(tag["contains"])
        if not tag or not tag["complete"]:
            unknown.append(line["ingredientId"])
    allergens = None if unknown or not found else sorted(found)
    return allergens, {"contains": sorted(found), "unknownFrom": sorted(set(unknown)), "verified": False}


def display(line, entry):
    """The line as shown. Built from the data, so it cannot disagree with it."""
    name = entry["names"]["*"]
    if line["unit"] == "to-taste":
        text = "%s, to taste" % name
    elif line["unit"] == "piece":
        text = "%g %s" % (line["quantity"], name)
    else:
        text = "%g %s %s" % (line["quantity"], line["unit"], name)
    return "%s, %s" % (text, line["prep"]) if line.get("prep") else text


def check(batches, catalogue_list, tags, existing, equipment):
    check_tags(tags)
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
            lines = [dict(i, name=catalogue[i["ingredientId"]]["names"]["*"], original=display(i, catalogue[i["ingredientId"]]))
                     for i in recipe["ingredients"]]
            passed.append(dict(recipe, ingredients=lines, allergens=allergens, allergenDraft=draft, status="script-checked"))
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
    parser.add_argument("--equipment", required=True)
    parser.add_argument("--existing", nargs="*", default=[])
    parser.add_argument("--out", required=True)
    parser.add_argument("batches", nargs="+")
    args = parser.parse_args(argv[1:])
    try:
        batches = [load(p) for p in args.batches]
        result = check(batches, load(args.catalogue), load(args.tags)["tags"] if args.tags else {},
                       [r for p in args.existing for r in load(p)],
                       set(load(args.equipment)))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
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
