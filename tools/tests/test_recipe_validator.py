"""Tests for tools/recipe_validator.py with planted faults. Made-up data only.

Run with the project environment: .venv/bin/python -m unittest discover -s tools/tests -p "test_recipe_validator.py"
"""

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import recipe_validator as v
except ImportError:  # system Python without pandas and jsonschema
    v = None


def ingredient(ident, category, name=None):
    return {"id": ident, "names": {"*": name or ident}, "category": category, "aliases": []}


CATALOGUE = [ingredient("oats", "Grains", "Oats"), ingredient("milk", "Dairy and eggs", "Milk"),
             ingredient("salt", "Pantry", "Salt"), ingredient("white-sugar", "Baking", "White sugar"),
             ingredient("chicken-breast", "Meat", "Chicken breast"), ingredient("biltong", "Meat", "Biltong")]


def line(ident, quantity=50, unit="g"):
    return {"ingredientId": ident, "quantity": quantity, "unit": unit}


GOOD = {"id": "oat-porridge", "title": "Oat porridge", "description": "A plain bowl of oats.", "mealType": "breakfast",
        "cuisine": "South African", "difficulty": "easy", "cookTimeMinutes": 10, "servings": 2,
        "dietTags": ["vegetarian"], "equipment": [], "ingredients": [line("oats", 100), line("milk", 400, "ml")],
        "steps": ["Put the oats and milk in a pot.", "Simmer for five minutes, stirring."]}


@unittest.skipIf(v is None, "pandas and jsonschema are not installed")
class Validator(unittest.TestCase):
    def run_one(self, existing=(), tags=None, **changes):
        recipe = dict(copy.deepcopy(GOOD), **changes)
        return v.check([{"recipes": [recipe]}], CATALOGUE, tags or {}, list(existing), set())

    def reasons(self, **changes):
        return " | ".join(p for f in self.run_one(**changes)["failed"] for p in f["problems"])

    def test_good_recipe_is_script_checked_never_verified(self):
        passed = self.run_one()["passed"]
        self.assertEqual(passed[0]["status"], "script-checked")
        self.assertNotIn("verified", passed[0])

    def test_planted_faults(self):
        cases = {
            "unknown ingredient id": {"ingredients": [line("oats"), line("moon-dust")]},
            "non-metric unit": {"ingredients": [line("oats", 1, "cup"), line("milk", 200, "ml")]},
            "implausible": {"ingredients": [line("oats"), line("salt", 40, "tsp")]},
            "deep-fried": {"steps": ["Mix the oats with milk.", "Deep-fry spoonfuls until golden."]},
            "added sugar": {"ingredients": [line("oats"), line("white-sugar", 100)]},
            "takeaway": {"title": "Oat burger"},
            "processed-meat": {"dietTags": [], "ingredients": [line("oats"), line("biltong", 200)]},
            "diet tag clashes": {"ingredients": [line("oats"), line("chicken-breast", 200)]},
            "food safety": {"dietTags": [], "ingredients": [line("oats"), line("chicken-breast", 200)]},
            "shape": {"dietTags": ["gluten-free"]},
        }
        for expected, changes in cases.items():
            with self.subTest(expected):
                self.assertIn(expected, self.reasons(**changes))

    def test_bypasses_found_in_review(self):
        """One case per hole the tester and code checker reported."""
        cook = lambda *steps: {"dietTags": [], "steps": list(steps)}
        cases = [
            ("deep-fried", {"steps": ["Heat 5 cm of oil in a pot.", "Fry the balls until golden brown."]}),
            ("fat", {"ingredients": [line("oats"), line("butter", 400)]}),
            ("takeaway", {"title": "Cheeseburger stack"}),
            ("takeaway", {"title": "Loaded fries"}),
            ("by weight or volume", {"ingredients": [line("oats"), line("biltong", 10, "slice")]}),
            ("by weight or volume", {"ingredients": [line("oats"), line("white-sugar", 10, "piece")]}),
            ("sweet dish", {"title": "Chocolate fudge cake", "mealType": "dinner"}),
            ("not a number", {"ingredients": [line("oats"), line("salt", float("nan"), "tsp")]}),
            ("may not carry", {"ingredients": [line("oats"), line("salt", 500, "to-taste")]}),
            ("tiny", {"ingredients": [line("oats"), line("milk", 0.001)]}),
            ("non-metric unit in the text", cook("Add 2 cups water to the pot.", "Simmer until thick and soft.")),
            ("food safety", dict(cook("Fry the chicken gently.", "Do not wait until cooked through."), ingredients=[line("oats"), line("chicken-breast", 200)])),
            ("food safety", dict(cook("Preheat the oven to 75C.", "Bake the chicken for a bit."), ingredients=[line("oats"), line("chicken-breast", 200)])),
            ("diet tag", {"ingredients": [line("oats"), line("pilchards")]}),
            ("vegan", {"dietTags": ["vegan"], "ingredients": [line("oats"), line("tennis-biscuits", 20)]}),
            ("no matching ingredient", cook("Stir in the peanut butter and eggs.", "Simmer until thick and soft.")),
        ]
        catalogue = CATALOGUE + [ingredient("butter", "Dairy and eggs", "Butter"), ingredient("pilchards", "Tins", "Pilchards"),
                                 ingredient("tennis-biscuits", "Baking", "Tennis biscuits")]
        for expected, changes in cases:
            with self.subTest(expected=expected, changes=changes):
                recipe = dict(copy.deepcopy(GOOD), **changes)
                failed = v.check([{"recipes": [recipe]}], catalogue, {}, [], set())["failed"]
                self.assertIn(expected, " | ".join(p for f in failed for p in f["problems"]))

    def test_near_duplicates(self):
        self.assertIn("title", self.reasons(existing=[dict(GOOD, id="other", title="Quick easy oats porridge")]))
        self.assertIn("ingredients", self.reasons(existing=[dict(GOOD, id="other", title="Something else entirely")]))

    def test_a_batch_may_not_bring_ingredients(self):
        with self.assertRaises(ValueError):
            v.check([{"recipes": [], "newIngredients": []}], CATALOGUE, {}, [], set())

    def test_allergens_stay_null_and_the_list_is_a_draft(self):
        tag = lambda contains, complete=True: {"contains": contains, "complete": complete}
        passed = self.run_one(tags={"milk": tag(["milk"]), "oats": tag(["gluten-cereals"], False)})["passed"][0]
        self.assertIsNone(passed["allergens"])
        self.assertEqual(passed["allergensDraft"], ["gluten-cereals", "milk"])
        self.assertEqual(passed["allergensDraftUnknownFrom"], ["oats"])
        for bad in ({"milk": "milk"}, {"milk": tag(["mlik"])}, {"milk": tag(["dairy"])}):
            with self.assertRaises(ValueError):
                self.run_one(tags=bad)

    def test_second_review_round(self):
        chicken = [line("oats"), line("chicken-breast", 200)]
        done = "Check that the chicken is cooked through, with no pink left."
        for steps in (["Fry the chicken.", "Check the rice is cooked through."], ["Fry the chicken.", "Never wait until cooked through."],
                      ["Cook the oats until cooked through, then add raw chicken.", "Serve it warm."]):
            self.assertIn("food safety", self.reasons(dietTags=[], ingredients=chicken, steps=steps))
        self.assertEqual(self.run_one(dietTags=[], ingredients=chicken, steps=["Fry the chicken well.", done])["failed"], [])
        for word in ("pesto", "ghee", "noodles", "chopped nuts", "peanut sauce"):
            self.assertIn("no matching ingredient", self.reasons(description="A bowl with %s on top." % word))
        self.assertIn("shape", self.reasons(ingredients=[dict(line("oats"), prep="topped with peanut butter"), line("milk")]))
        for text in ("Toast the cumin in a dry pan.", "Add a pinch of cream of tartar."):
            self.assertEqual(self.run_one(steps=[text, "Simmer until thick."])["failed"], [])
        self.assertEqual(self.run_one(title="Potato cakes", mealType="lunch")["failed"], [])


    def test_display_is_built_from_the_data(self):
        self.assertEqual(self.run_one()["passed"][0]["ingredients"][0]["original"], "100 g Oats")


if __name__ == "__main__":
    unittest.main()
