"""Tests for tools/recipe_census.py. Standard library only.

Run from the repo root:
    python3 -m unittest discover -s tools/tests -v

Each test builds two small git repositories in a temporary folder, with
planted faults the census must catch, and runs the script as a separate
process (python3 -I), the same way it runs on the real clones.
"""

import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "recipe_census.py"


def recipe(title, ingredients, steps, extra=""):
    lines = ["---", f'title: "{title}"', "date: 2021-03-10", "---", ""]
    if extra:
        lines += [extra, ""]
    lines += ["## Ingredients", ""] + [f"- {i}" for i in ingredients]
    lines += ["", "## Directions", ""] + [f"{n}. {s}" for n, s in enumerate(steps, 1)]
    return "\n".join(lines) + "\n"


PANCAKES = recipe(
    "Pancakes",
    ["200 g flour", "300 ml milk", "2 eggs"],
    ["Whisk everything.", "Fry in a hot pan for 2 minutes a side."],
    extra="Contains eggs and dairy.",
)
SOUP = recipe(
    "Tomato soup",
    ["800 g tomatoes", "1 onion", "500 ml stock", "1 tbsp oil"],
    ["Soften the onion in the oil.", "Add tomatoes and stock.", "Simmer for 20 minutes and blend."],
)
SOUP_EDITED = SOUP.replace("Simmer for 20 minutes", "Simmer for 25 minutes")
GUMBO = recipe(
    "Gumbo",
    ["2 cups rice", "1 lb sausage"],
    ["Cook the rice.", "Brown the sausage at 350 F."],
    extra="Adapted from my grandmother's cookbook.",
)
LINKED = recipe(
    "Flatbread",
    ["250 g flour", "150 ml water"],
    ["Mix and rest.", "Cook in a dry pan."],
    extra="Method from https://example.com/flatbread-recipe",
)


def git(cwd, *args):
    subprocess.run(
        ["git", "-c", "user.name=test", "-c", "user.email=test@example.com", *args],
        cwd=cwd, check=True, capture_output=True,
    )


def make_repo(root, files):
    root.mkdir(parents=True)
    for rel, data in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, bytes):
            path.write_bytes(data)
        else:
            path.write_text(data, encoding="utf-8")
    git(root, "init", "-q")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "fixture")
    out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True)
    return out.stdout.strip()


class RecipeCensusTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.clones = base / "clones"
        commit_a = make_repo(self.clones / "repo-a", {
            "content/_index.md": "---\ntitle: Home\n---\nWelcome.\n",
            "content/pancakes.md": PANCAKES,
            "content/soup.md": SOUP,
            "content/gumbo.md": GUMBO,
            "static/pix/a.png": b"image-one",
        })
        commit_b = make_repo(self.clones / "repo-b", {
            "recipes/alice/pancakes.md": PANCAKES,
            "recipes/bob/soup.md": SOUP_EDITED,
            "recipes/bob/flatbread.md": LINKED,
            "public/a-copy.png": b"image-one",
            "public/b.png": b"image-two",
        })
        self.sources = base / "sources.json"
        self.write_sources([
            {"name": "repo-a", "url": "https://example.com/a", "commit": commit_a, "content": "content"},
            {"name": "repo-b", "url": "https://example.com/b", "commit": commit_b, "content": "recipes"},
        ])
        self.out = base / "out"
        self.report = base / "report.md"

    def tearDown(self):
        self.tmp.cleanup()

    def write_sources(self, repos):
        self.sources.write_text(json.dumps({"repos": repos}), encoding="utf-8")

    def run_census(self, out=None, report=None):
        return subprocess.run(
            [sys.executable, "-I", str(SCRIPT), "--sources", str(self.sources),
             "--clones", str(self.clones), "--out", str(out or self.out),
             "--report", str(report or self.report), "--date", "2026-12-14"],
            capture_output=True, text=True,
        )

    def rows(self):
        with (self.out / "recipes.csv").open(encoding="utf-8") as handle:
            return list(csv.DictReader(handle))

    def test_counts_and_planted_duplicates(self):
        result = self.run_census()
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = self.rows()
        self.assertEqual(len(rows), 6)  # _index.md is not a recipe
        report = self.report.read_text(encoding="utf-8")
        self.assertIn("repo-a @", report)
        self.assertIn("3 recipes, 1 other .md skipped", report)
        self.assertIn("Recipe files: 6. Distinct recipes after joining duplicates: 4.", report)
        self.assertIn("Exact duplicate files: 1. Near-duplicate links (ratio >= 0.9): 1.", report)
        groups = {r["path"]: r["group"] for r in rows}
        self.assertEqual(groups["content/pancakes.md"], groups["recipes/alice/pancakes.md"])
        self.assertEqual(groups["content/soup.md"], groups["recipes/bob/soup.md"])
        self.assertNotEqual(groups["content/gumbo.md"], groups["recipes/bob/flatbread.md"])

    def test_planted_flags(self):
        self.assertEqual(self.run_census().returncode, 0)
        flagged = {name: sorted(r["path"] for r in self.rows() if r[name])
                   for name in ("non_metric_units", "outside_source_phrase", "outside_link", "no_allergen_info")}
        self.assertEqual(flagged["non_metric_units"], ["content/gumbo.md"])
        self.assertEqual(flagged["outside_source_phrase"], ["content/gumbo.md"])
        self.assertEqual(flagged["outside_link"], ["recipes/bob/flatbread.md"])
        self.assertEqual(len(flagged["no_allergen_info"]), 4)  # all but the two pancake files
        self.assertNotIn("content/pancakes.md", flagged["no_allergen_info"])

    def test_spoons_are_not_flagged_as_non_metric(self):
        self.assertEqual(self.run_census().returncode, 0)
        soup = [r for r in self.rows() if r["path"] == "content/soup.md"][0]
        self.assertEqual(soup["non_metric_units"], "")  # "1 tbsp oil" only

    def test_images_counted_by_content(self):
        self.assertEqual(self.run_census().returncode, 0)
        self.assertIn("Image files: 3; distinct by content: 2;", self.report.read_text(encoding="utf-8"))

    def test_same_input_gives_identical_output(self):
        base = Path(self.tmp.name)
        self.assertEqual(self.run_census(base / "o1", base / "r1.md").returncode, 0)
        self.assertEqual(self.run_census(base / "o2", base / "r2.md").returncode, 0)
        self.assertEqual((base / "o1/recipes.csv").read_bytes(), (base / "o2/recipes.csv").read_bytes())
        self.assertEqual((base / "r1.md").read_bytes(), (base / "r2.md").read_bytes())

    def test_report_is_40_lines_or_fewer(self):
        self.assertEqual(self.run_census().returncode, 0)
        self.assertLessEqual(len(self.report.read_text(encoding="utf-8").splitlines()), 40)

    def test_refuses_wrong_commit(self):
        repos = json.loads(self.sources.read_text(encoding="utf-8"))["repos"]
        repos[0]["commit"] = "0" * 40
        self.write_sources(repos)
        result = self.run_census()
        self.assertEqual(result.returncode, 2)
        self.assertIn("expected 0000", result.stderr)
        self.assertFalse(self.report.exists())

    def test_refuses_missing_clone(self):
        repos = json.loads(self.sources.read_text(encoding="utf-8"))["repos"]
        repos[1]["name"] = "not-cloned"
        self.write_sources(repos)
        result = self.run_census()
        self.assertEqual(result.returncode, 2)
        self.assertIn("missing clone", result.stderr)


# Planted fault: ingredients split into groups under level-2 headings, as in
# foss.cooking/src/content/recipes/oliver/pancakes.md. "## Dry" and "## Wet"
# are groups inside Ingredients, not new sections.
SPLIT_GROUPS = """---
title: "Split pancakes"
---

## Ingredients

## Dry
- 1 cup flour
- 2 tbsp sugar

## Wet
- 1 egg

## Directions

1. Mix dry, then wet.
2. Fry.
"""


class SplitIngredientGroupsTest(unittest.TestCase):
    def test_level_two_ingredient_groups_are_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            commit = make_repo(base / "clones" / "repo-c", {"content/split.md": SPLIT_GROUPS})
            sources = base / "sources.json"
            sources.write_text(json.dumps({"repos": [
                {"name": "repo-c", "url": "https://example.com/c", "commit": commit, "content": "content"},
            ]}), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-I", str(SCRIPT), "--sources", str(sources),
                 "--clones", str(base / "clones"), "--out", str(base / "out"),
                 "--report", str(base / "report.md"), "--date", "2026-12-14"],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            with (base / "out" / "recipes.csv").open(encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 1, "the recipe was skipped as not a recipe")
            self.assertEqual(rows[0]["ingredients"], "3")
            self.assertEqual(rows[0]["steps"], "2")
            self.assertEqual(rows[0]["non_metric_units"], "cup")


if __name__ == "__main__":
    unittest.main()
