#!/usr/bin/env python3
"""Check drafted recipes before they may be loaded into the test database.

A pass means "script-checked". It never means verified: a person still has to
judge taste, safety, health and allergens. Needs pandas and jsonschema
(tools/requirements.txt). No network and no database.

Usage:
    .venv/bin/python tools/recipe_validator.py --catalogue catalogue.json
        [--tags ingredientAllergens.json] [--existing recipes.json ...]
        --out checked.json batch.json [batch.json ...]

A batch file is {"recipes": [...]}. New ingredients go through tools/catalogue_step.py.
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
ALLERGENS = {"celery", "gluten-cereals", "crustaceans", "eggs", "fish", "lupin", "milk", "molluscs", "mustard",
             "peanuts", "sesame", "soybeans", "sulphites", "tree-nuts"}
PREPS = {"chopped", "finely chopped", "roughly chopped", "sliced", "thinly sliced", "diced", "grated", "minced",
         "crushed", "cubed", "halved", "quartered", "mashed", "cooked", "uncooked", "drained", "rinsed",
         "drained and rinsed", "soaked", "melted", "softened", "peeled", "peeled and chopped", "peeled and grated",
         "trimmed", "shredded", "torn", "zested", "juiced", "toasted", "roasted", "boiled", "beaten", "frozen",
         "thawed", "ground", "whole", "at room temperature", "for serving", "to garnish"}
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
MEAT_WORDS = re.compile(r"chicken|turkey|pork|beef|lamb|duck|poultry|\bmince\b|-mince|gammon|oxtail|\bveal\b|\bliver\b|venison|ostrich|drumstick|gelatin|lard|wors|biltong|sausage|bacon|salami|polony|\bham\b|chorizo|pepperoni|frankfurter|pastrami|prosciutto|cabanossi")
FISH_WORDS = re.compile(r"fish|hake|tuna|salmon|sardine|pilchard|anchov|snoek|prawn|shrimp|mussel|squid|calamari|crab|lobster|oyster")
NOT_METRIC_TEXT = re.compile(r"\d\s*(cups?|oz|ounces?|lbs?|pounds?|pints?|quarts?|inch(es)?)\b|\d\s*°?\s*F\b|fahrenheit", re.I)
# The one accepted doneness sentence, matched whole, so it cannot be negated or be about another food.
DONENESS = re.compile(r"check that the (chicken|turkey|pork|mince|meat|meatballs|sausages?) (is|are) cooked through, "
                      r"with no pink (left|inside)\.", re.I)
# Words in text that a fixed phrase makes harmless.
HARMLESS = re.compile(r"butter beans?|cream of tartar|toast(ed|ing)? the (cumin|seeds|spices|coconut|oats)", re.I)
SAVOURY = re.compile(r"fish|hake|potato|rice|bean|lentil|vegetable|sweetcorn|chickpea|crab|salmon|tuna|spinach", re.I)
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
    (r"\bnuts\b", r"almond|walnut|peanut|cashew|pecan|hazelnut|pistachio"),
    (r"noodles?", r"noodle"),
    (r"spaghetti|macaroni|penne|lasagne|\bpasta\b", r"pasta|spaghetti"),
    (r"couscous", r"couscous"),
    (r"pesto|ghee|worcestershire|hummus|\bstock cube", r"^$"),
    (r"\bfish\b|hake|tuna|salmon|sardines?|pilchards?|snoek|anchov\w+", r"fish|hake|tuna|salmon|sardine|pilchard|snoek|anchov"),
    (r"\bflour\b", r"flour|maize-meal"),
    (r"\bbread\b|\bon toast\b|barley|\bwheat\b", r"bread|pita|wraps|rolls|barley|wheat|bulgur|crackers"),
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
                           "unit": {"type": "string"}, "prep": {"enum": sorted(PREPS)}}}},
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
        names = " ".join(catalogue.get(ident, {}).get("names", {}).values()).lower()
        if kind == "count" and (ident in SUGARS or ident in OILS or ident in ("salt", "butter") or PROCESSED.search(ident + " " + names)):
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
    prose = HARMLESS.sub(" ", " ".join([recipe["title"], recipe["description"], steps]))
    for pattern, backing in STEP_WORDS:
        found = re.search(pattern, prose, re.I)
        if found and not any(re.search(backing, i) for i in ids):
            problems.append("text names '%s' with no matching ingredient" % found.group(0).lower())
    if NOT_METRIC_TEXT.search(steps + " " + recipe["description"]):
        problems.append("non-metric unit in the text")
    text = " ".join(recipe["steps"] + [recipe["title"]] + [i.get("prep", "") for i in recipe["ingredients"]])
    if DEEP_FRY.search(text):
        problems.append("healthy-only: deep-fried")
    if TAKEAWAY.search(recipe["title"]):
        problems.append("healthy-only: takeaway-style dish")
    sugar = float(sum(r.amount * SUGARS[r.id] for r in table.itertuples() if r.id in SUGARS and r.kind != "count"))
    sweet = bool(SWEET_TITLE.search(recipe["title"])) and not SAVOURY.search(HARMLESS.sub(" ", recipe["title"].replace("sweet potato", "potato")))
    if sweet and recipe["mealType"] not in ("dessert", "snack", "breakfast"):
        problems.append("healthy-only: a sweet dish filed as %s" % recipe["mealType"])
    limit = 12 if sweet or recipe["mealType"] in ("dessert", "snack", "drink") else 20
    if sugar > limit:
        problems.append("healthy-only: %.0f g added sugar per serving (limit %d)" % (sugar, limit))
    processed = float(sum(r.amount for r in table.itertuples() if r.kind != "count" and PROCESSED.search(
        "%s %s" % (r.id, " ".join(catalogue.get(r.id, {}).get("names", {}).values()).lower()))))
    if processed > 40 or (PROCESSED.search(recipe["title"].lower()) and processed > 25):
        problems.append("healthy-only: processed-meat-centred")

    def words(ident):
        return "%s %s" % (ident, " ".join(catalogue.get(ident, {}).get("names", {}).values()).lower())

    stock_free = [i for i in ids if "vegetable-stock" != i]
    def is_animal(ident):
        entry = catalogue.get(ident, {})
        if "vegetarian" in entry:  # set explicitly by the catalogue step
            return not entry["vegetarian"]
        return (entry.get("category") in ANIMAL_CATEGORIES or ident in MEAT_IN_PANTRY
                or bool(MEAT_WORDS.search(words(ident)) or FISH_WORDS.search(words(ident))))

    animal = [i for i in stock_free if is_animal(i)]
    if recipe["dietTags"] and animal:
        problems.append("diet tag clashes with %s" % ", ".join(animal))
    not_vegan = sorted({i for i in ids if i in NOT_VEGAN or catalogue.get(i, {}).get("vegan") is False})
    if "vegan" in recipe["dietTags"] and not_vegan:
        problems.append("vegan tag clashes with %s" % ", ".join(not_vegan))
    if any(RISKY.search(words(i)) and "stock" not in i and i not in ("biltong", "droewors") for i in ids):
        sentences = [t.strip() for t in re.split(r"(?<=[.!?])\s+", steps)]
        if not any(DONENESS.fullmatch(t) for t in sentences):
            problems.append("food safety: needs the sentence 'Check that the chicken is cooked through, with no pink left.'")
    pulses = [i for i in recipe["ingredients"] if i["ingredientId"] in ("red-kidney-beans", "sugar-beans")
              and i.get("prep") not in ("drained", "drained and rinsed", "cooked", "boiled")]
    if pulses and not re.search(r"\bboil", steps, re.I):
        problems.append("food safety: dried beans must be boiled")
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
                or not isinstance(tag.get("contains"), list) or not all(x in ALLERGENS for x in tag["contains"])):
            raise ValueError("bad allergen tag for %s" % ident)


def compute_allergens(recipe, tags):
    """Draft union of the ingredient tags, and the ingredients whose tags are not
    complete. The recipe's `allergens` stays null until a person reviews."""
    found, unknown = set(), []
    for line in recipe["ingredients"]:
        tag = tags.get(line["ingredientId"])
        if tag:
            found.update(tag["contains"])
        if not tag or not tag["complete"]:
            unknown.append(line["ingredientId"])
    return sorted(found), sorted(set(unknown))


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
    if any("newIngredients" in batch for batch in batches):
        raise ValueError("a batch may not bring ingredients; add them with tools/catalogue_step.py")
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
            draft, unknown = compute_allergens(recipe, tags)
            lines = [dict(i, name=catalogue[i["ingredientId"]]["names"]["*"], original=display(i, catalogue[i["ingredientId"]]))
                     for i in recipe["ingredients"]]
            passed.append(dict(recipe, ingredients=lines, allergens=None, allergensDraft=draft,
                               allergensDraftUnknownFrom=unknown, status="script-checked"))
    return {"passed": passed, "failed": failed}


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
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError) as error:
        print("error: %s: %s" % (type(error).__name__, error), file=sys.stderr)
        return 2
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=1)
    print("script-checked: %d | failed: %d" % (len(result["passed"]), len(result["failed"])))
    if result["failed"]:
        reasons = pd.Series([re.split(r"[:(]| of | with ", p)[0].strip() for f in result["failed"] for p in f["problems"]])
        for reason, count in reasons.value_counts().items():
            print("  %s: %d" % (reason, count))
    return 1 if result["failed"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
