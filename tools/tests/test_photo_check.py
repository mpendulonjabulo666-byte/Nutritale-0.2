"""Tests for tools/photo_check.py. Standard library only.

Run from the repo root:
    python3 -m unittest discover -s tools/tests -p "test_photo*.py" -v

Each test builds small image files with planted faults and runs the
script as a separate process (python3 -I).
"""

import csv
import json
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "photo_check.py"


def png(width, height, extra_chunks=(), cut=0):
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + b"\x80" * (width * 3) for _ in range(height))
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + b"".join(chunk(k, b) for k, b in extra_chunks)
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    return data[:-cut] if cut else data


def tiff_with_gps():
    # little-endian TIFF: IFD0 at 8 with one entry (GPS IFD pointer -> 26), GPS IFD with one entry
    ifd0 = struct.pack("<H", 1) + struct.pack("<HHII", 0x8825, 4, 1, 26) + struct.pack("<I", 0)
    gps = struct.pack("<H", 1) + struct.pack("<HHI4s", 0x0001, 2, 2, b"S\x00\x00\x00") + struct.pack("<I", 0)
    return b"II*\x00" + struct.pack("<I", 8) + ifd0 + gps


def jpeg(width, height, with_gps=False):
    def segment(marker, body):
        return b"\xff" + bytes([marker]) + struct.pack(">H", len(body) + 2) + body
    parts = [b"\xff\xd8"]
    if with_gps:
        parts.append(segment(0xE1, b"Exif\x00\x00" + tiff_with_gps()))
    parts.append(segment(0xC0, struct.pack(">BHHB", 8, height, width, 1) + b"\x01\x11\x00"))
    parts.append(segment(0xDA, b"\x01\x01\x00\x00\x3f\x00"))
    parts.append(b"\x12\x34\x56\xff\xd9")
    return b"".join(parts)


class PhotoCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.images = base / "images"
        self.images.mkdir()
        files = {
            "good.png": png(800, 600),
            "dup-a.png": png(810, 600),
            "dup-b.png": png(810, 600),
            "gps.jpg": jpeg(1200, 900, with_gps=True),
            "clean.jpg": jpeg(1200, 900),
            "png-gps.png": png(800, 600, extra_chunks=[(b"eXIf", tiff_with_gps())]),
            "cut.png": png(800, 600, cut=5),
            "tiny.png": png(40, 30),
            "unrecorded.png": png(900, 700),
            "no-licence.jpg": jpeg(1000, 800),
        }
        for name, data in files.items():
            (self.images / name).write_bytes(data)
        records = [{"path": n, "licence": "CC0", "source": "https://example.com/" + n}
                   for n in files if n not in ("unrecorded.png",)]
        for r in records:
            if r["path"] == "no-licence.jpg":
                r["licence"] = ""
        records.append({"path": "missing-file.png", "licence": "CC0", "source": "https://example.com/x"})
        self.assets = base / "assets.json"
        self.assets.write_text(json.dumps(records), encoding="utf-8")
        self.out = base / "out"
        self.report = base / "report.md"
        self.result = subprocess.run(
            [sys.executable, "-I", str(SCRIPT), "--images", str(self.images), "--assets", str(self.assets),
             "--out", str(self.out), "--report", str(self.report)],
            capture_output=True, text=True,
        )
        with (self.out / "photo_check.csv").open(encoding="utf-8") as handle:
            self.rows = {r["path"]: r for r in csv.DictReader(handle)}

    def tearDown(self):
        self.tmp.cleanup()

    def problems(self, name):
        return self.rows[name]["problems"]

    def test_exit_code_is_1_when_any_image_fails(self):
        self.assertEqual(self.result.returncode, 1, self.result.stderr)

    def test_clean_images_pass_with_their_sizes(self):
        self.assertEqual(self.rows["good.png"]["result"], "PASS")
        self.assertEqual((self.rows["good.png"]["width"], self.rows["good.png"]["height"]), ("800", "600"))
        self.assertEqual(self.rows["clean.jpg"]["result"], "PASS")
        self.assertEqual((self.rows["clean.jpg"]["width"], self.rows["clean.jpg"]["height"]), ("1200", "900"))

    def test_gps_is_found_in_jpeg_and_png(self):
        self.assertIn("GPS location in file", self.problems("gps.jpg"))
        self.assertIn("GPS location in file", self.problems("png-gps.png"))
        self.assertNotIn("GPS", self.problems("clean.jpg"))

    def test_duplicate_by_hash(self):
        self.assertIn("duplicate of dup-a.png", self.problems("dup-b.png"))
        self.assertNotIn("duplicate", self.problems("dup-a.png"))

    def test_cut_file_does_not_open(self):
        self.assertIn("does not open", self.problems("cut.png"))

    def test_small_image_is_flagged(self):
        self.assertIn("small: 40x30", self.problems("tiny.png"))

    def test_assets_record_rules(self):
        self.assertIn("no assets record", self.problems("unrecorded.png"))
        self.assertIn("assets record has no licence", self.problems("no-licence.jpg"))

    def test_report_counts_and_length(self):
        text = self.report.read_text(encoding="utf-8")
        self.assertIn("- Images: 10. PASS: 3. FAIL: 7.", text)
        self.assertIn("Assets records with no image file: 1.", text)
        self.assertLessEqual(len(text.splitlines()), 40)


if __name__ == "__main__":
    unittest.main()
