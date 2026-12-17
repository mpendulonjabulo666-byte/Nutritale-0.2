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
    return {"ingredientId": ident, "name": ident, "quantity": quantity, "unit": unit, "original": "%s %s %s" % (quantity, unit, ident)}


GOOD = {"id": "oat-porridge", "title": "Oat porridge", "description": "A plain bowl of oats.", "mealType": "breakfast",
        "cuisine": "South African", "difficulty": "easy", "cookTimeMinutes": 10, "servings": 2,
        "dietTags": ["vegetarian"], "equipment": [], "ingredients": [line("oats", 100), line("milk", 400, "ml")],
        "steps": ["Put the oats and milk in a pot.", "Simmer for five minutes, stirring."]}


@unittest.skipIf(v is None, "pandas and jsonschema are not installed")
class Validator(unittest.TestCase):
    def run_one(self, existing=(), tags=None, new=(), **changes):
        recipe = dict(copy.deepcopy(GOOD), **changes)
        return v.check([{"recipes": [recipe], "newIngredients": list(new)}], CATALOGUE, tags or {}, list(existing), set())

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

    def test_near_duplicate_title(self):
        self.assertIn("title", self.reasons(existing=[dict(GOOD, id="other", title="Oats porridge")]))

    def test_allergens_unknown_unless_every_ingredient_is_tagged(self):
        partial = self.run_one(tags={"milk": ["milk"]})["passed"][0]
        self.assertIsNone(partial["allergens"])
        self.assertEqual(partial["allergenDraft"], {"contains": ["milk"], "unknownFrom": ["oats"]})
        full = self.run_one(tags={"milk": ["milk"], "oats": ["gluten-cereals"]})["passed"][0]
        self.assertEqual(full["allergens"], ["gluten-cereals", "milk"])
        self.assertIsNone(self.run_one(tags={"milk": [], "oats": []})["passed"][0]["allergens"])

    def test_new_ingredient_may_not_copy_an_old_one(self):
        result = self.run_one(new=[ingredient("rolled-grain", "Grains", "Oat")])
        self.assertEqual(result["rejectedIngredients"][0]["id"], "rolled-grain")


if __name__ == "__main__":
    unittest.main()
