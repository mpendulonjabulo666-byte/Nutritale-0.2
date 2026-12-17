"""Tests for tools/legacy_recipes.py. Standard library only.

Run from the repo root:
    python3 -m unittest discover -s tools/tests -p "test_legacy*.py" -v

The PHP below is made up for the test; no legacy recipe is copied here.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "legacy_recipes.py"

SEED = r"""<?php
// comment with ] and 'quote
function seed(): array
{
    return [
        [
            'id' => 'a', 'title' => 'Baker\'s test', 'cook_time' => 10,
            'allergens' => [], # trailing comment
            'ingredients' => [['Salt', 0.5, 'tsp', '1/2 tsp', 'pantry']],
            'steps' => ['Mix // not a comment.'],
        ],
    ];
}
"""
BATCH = """<?php
return [['id' => 'b', 'ingredients' => ['Milk|1|cup|1 cup|dairy'], 'steps' => ['Pour.']]];
"""


def run(seed, batch=BATCH):
    with tempfile.TemporaryDirectory() as tmp:
        data = Path(tmp)
        (data / "draft_recipes").mkdir()
        (data / "seed_recipes.php").write_text(seed, encoding="utf-8")
        (data / "draft_recipes" / "batch1.php").write_text(batch, encoding="utf-8")
        return subprocess.run([sys.executable, "-I", str(SCRIPT), str(data)], capture_output=True, text=True)


class LegacyRecipes(unittest.TestCase):
    def test_reads_both_shapes(self):
        result = run(SEED)
        self.assertEqual(result.returncode, 0, result.stderr)
        first, second = json.loads(result.stdout)
        self.assertEqual(first["title"], "Baker's test")
        self.assertEqual(first["allergens"], [])
        self.assertEqual(first["steps"], ["Mix // not a comment."])
        self.assertEqual(first["file"], "seed_recipes.php")
        self.assertEqual(second["file"], "draft_recipes/batch1.php")
        self.assertEqual(
            second["ingredients"],
            [{"name": "Milk", "quantity": 1.0, "unit": "cup", "display": "1 cup", "category": "dairy"}],
        )

    def test_refuses_code_instead_of_data(self):
        result = run("<?php\nreturn [['id' => strtolower('A')]];\n")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")

    def test_refuses_mixed_array(self):
        result = run("<?php\nreturn [['id' => 'a', 'lost']];\n")
        self.assertEqual(result.returncode, 2)
        self.assertIn("mixes", result.stderr)

    def test_refuses_short_ingredient_line(self):
        result = run(SEED, "<?php\nreturn [['id' => 'b', 'ingredients' => ['Milk|1']]];\n")
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
