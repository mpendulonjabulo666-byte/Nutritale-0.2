"""Tests for tools/equipment_gap.py. Made-up steps only."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from equipment_gap import gaps  # noqa: E402


class EquipmentGap(unittest.TestCase):
    def test_finds_needs_once_per_recipe(self):
        found = gaps([{"id": "a", "steps": ["Mash the beans.", "Mashed beans go in a jar."]},
                      {"id": "b", "steps": ["Refrigerate overnight."]}])
        self.assertEqual(found["Masher (or fork)"], ["a"])
        self.assertEqual(found["Airtight container or jar"], ["a"])
        self.assertEqual(found["Fridge"], ["b"])

    def test_listed_equipment_is_not_a_gap(self):
        self.assertEqual(gaps([{"id": "a", "steps": ["Whisk in a mixing bowl and bake in the oven."]}]), {})


if __name__ == "__main__":
    unittest.main()
