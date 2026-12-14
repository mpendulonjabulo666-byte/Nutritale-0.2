"""Tests for tools/allergen_compare.py and tools/pdf_text.py. Standard library only.

Run from the repo root:
    python3 -m unittest discover -s tools/tests -p "test_allergen*.py" -v
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


compare = load("allergen_compare")
pdf_text = load("pdf_text")

DRAFT_2023 = (
    "“colourant” means a colour; “common allergen ” means egg, cow’s milk, crustaceans , "
    "molluscs, fish, peanuts, soybeans, tree nuts and any significant cereals as well as "
    "ingredients derived from these foodstuffs, and which have retained their allergenicity "
    "in the final end product and includes sulphites ; “comparative claim” means a claim"
)
# Planted fault: crustaceans and molluscs as one group, no sulphites.
OLDER_STYLE = (
    "“common allergen” means egg, cow’s milk, crustaceans and molluscs, fish, peanuts, "
    "soybeans, tree nuts and significant cereals as well as ingredients derived from these "
    "foodstuffs; “other” means"
)


class SplitTest(unittest.TestCase):
    def test_2023_draft_gives_nine_groups_plus_sulphites(self):
        parts = compare.split_groups(compare.find_definition(DRAFT_2023))
        self.assertEqual(parts["groups"], ["egg", "cow’s milk", "crustaceans", "molluscs", "fish",
                                           "peanuts", "soybeans", "tree nuts", "significant cereals"])
        self.assertEqual(parts["also_included"], ["sulphites"])

    def test_joined_group_is_split_and_counted_differently(self):
        parts = compare.split_groups(compare.find_definition(OLDER_STYLE))
        self.assertEqual(parts["also_included"], [])
        self.assertEqual(len(parts["groups"]), 8)
        self.assertIn("crustaceans and molluscs", parts["groups"])

    def test_missing_definition_is_reported(self):
        self.assertIsNone(compare.find_definition("no definitions here"))


class ReportTest(unittest.TestCase):
    def test_report_marks_disagreement_and_stays_short(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "a.txt").write_text(DRAFT_2023, encoding="utf-8")
            (base / "b.txt").write_text(OLDER_STYLE, encoding="utf-8")
            (base / "manifest.json").write_text(json.dumps([
                {"name": "a.pdf", "url": "https://example.com/a.pdf", "fetched_at_utc": "x", "sha256": "ab" * 32}
            ]), encoding="utf-8")
            report = base / "r.md"
            result = subprocess.run(
                [sys.executable, "-I", str(TOOLS / "allergen_compare.py"), "--sources", str(base),
                 "--plan-groups", "8 or 9", "--report", str(report), "a", "b"],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            text = report.read_text(encoding="utf-8")
            self.assertIn("All texts give the same list: no.", text)
            self.assertIn("https://example.com/a.pdf", text)
            self.assertIn("URL not in manifest", text)
            self.assertLessEqual(len(text.splitlines()), 40)


class PdfTextTest(unittest.TestCase):
    def test_reads_tj_and_tj_array_text(self):
        content = b"BT /F1 12 Tf 72 700 Td (common allergen) Tj 0 -14 Td [(egg,) -250 (fish)] TJ ET"
        stream = zlib.compress(content)
        pdf = (b"%%PDF-1.4\n1 0 obj\n<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(stream)
               + stream + b"\nendstream\nendobj\n%%EOF\n")
        self.assertEqual(pdf_text.pdf_text(pdf), "common allergen\negg, fish")

    def test_text_stream_after_an_image_object_is_read(self):
        # Planted fault: scanned Gazette pages put an image XObject before the
        # hidden text layer; the reader must not mix the two objects' headers.
        image = b"1 0 obj\n<< /Type /XObject /Subtype /Image /Length 3 >>\nstream\nabc\nendstream\nendobj\n"
        content = zlib.compress(b"BT /F1 9 Tf 10 10 Td (tree nuts) Tj ET")
        text = (b"2 0 obj\n<< /Length %d /Filter /FlateDecode /DecodeParms << /Columns 1 >> >>\nstream\n"
                % len(content)) + content + b"endstream\nendobj\n"
        self.assertEqual(pdf_text.pdf_text(b"%%PDF-1.6\n" + image + text + b"%%EOF\n"), "tree nuts")


if __name__ == "__main__":
    unittest.main()
