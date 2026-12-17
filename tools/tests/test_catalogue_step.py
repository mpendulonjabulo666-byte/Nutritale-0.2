import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalogue_step as c  # noqa: E402


def entry(**changes):
    base = {"id": "couscous", "names": {"*": "Couscous"}, "category": "Grains", "aliases": [], "vegetarian": True,
            "vegan": True, "allergens": {"contains": ["gluten-cereals"], "complete": True}}
    return dict(base, **changes)


class Step(unittest.TestCase):
    def test_good_entry(self):
        self.assertEqual(c.problems(entry(), []), [])

    def test_refusals(self):
        cases = [
            ("needs exactly", {k: x for k, x in entry().items() if k != "vegan"}),
            ("true or false", entry(vegan=None)),
            ("flagged vegetarian", entry(id="gammon", names={"*": "Gammon"}, category="Pantry")),
            ("flagged vegetarian", entry(id="ox-liver", names={"*": "Ox liver"}, category="Pantry")),
            ("canonical ids", entry(allergens={"contains": ["dairy"], "complete": True})),
            ("animal allergen", entry(allergens={"contains": ["milk"], "complete": True})),
            ("category", entry(category="Other")),
        ]
        for expected, bad in cases:
            with self.subTest(expected):
                self.assertIn(expected, " ".join(c.problems(bad, [])))

    def test_duplicate_name(self):
        self.assertIn("duplicates", " ".join(c.problems(entry(id="cous-cous"), [entry()])))


if __name__ == "__main__":
    unittest.main()
