#!/usr/bin/env python3
"""Photo check (T5/T6 in docs/PYTHON_TOOLING_PLAN.md). Standard library only.

Owner's rule (14 Dec 2026): every image needs an assets record with a
licence and a source before use. For each image file under --images it
checks:

1. assets record: a record for its path with a non-empty licence and source;
2. opens: the file structure is valid from start to end (PNG chunk CRCs
   and IEND, JPEG markers up to EOI, WebP RIFF size, GIF trailer). Without
   an image package pixels are NOT decoded, so a file can pass this and
   still show badly: a person looks at every photo before it ships;
3. size: bytes and width x height; flags images under --min-side pixels;
4. duplicates: identical files by sha256;
5. GPS: location data in EXIF (JPEG APP1, PNG eXIf, WebP EXIF chunk) or
   GPS fields in XMP.

Writes tools/out/photo_check.csv and a report of 40 lines or fewer.
Exit codes: 0 all passed, 1 at least one image failed, 2 bad input.
No network, no AI calls; image files are opened read-only.

Usage:
    python3 -I tools/photo_check.py --images path/to/photos \
        --assets path/to/assets.json --out tools/out \
        --report .agent-reports/photo-check.md

assets.json: a list of records such as
    {"path": "pot.jpg", "licence": "CC0", "source": "https://...", "credit": "..."}
"""

import argparse
import csv
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path
from typing import Dict, List, Optional, Tuple

EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_REPORT_LINES = 40
GPS_IFD_TAG = 0x8825


class Broken(Exception):
    """The file structure is not valid."""


# ---------------------------------------------------------------- EXIF


def exif_has_gps(tiff: bytes) -> bool:
    """True when IFD0 of a TIFF/EXIF block points to a GPS IFD with entries."""
    if len(tiff) < 8 or tiff[:2] not in (b"II", b"MM"):
        return False
    order = "<" if tiff[:2] == b"II" else ">"
    try:
        offset = struct.unpack(order + "I", tiff[4:8])[0]
        count = struct.unpack(order + "H", tiff[offset:offset + 2])[0]
        for i in range(count):
            entry = tiff[offset + 2 + 12 * i: offset + 14 + 12 * i]
            tag = struct.unpack(order + "H", entry[:2])[0]
            if tag == GPS_IFD_TAG:
                gps_offset = struct.unpack(order + "I", entry[8:12])[0]
                gps_count = struct.unpack(order + "H", tiff[gps_offset:gps_offset + 2])[0]
                return gps_count > 0
    except struct.error:
        return False
    return False


def xmp_has_gps(blob: bytes) -> bool:
    return b"GPSLatitude" in blob or b"GPSLongitude" in blob


# ---------------------------------------------------------------- formats


def check_png(data: bytes) -> Tuple[int, int, bool]:
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise Broken("not a PNG signature")
    pos, width, height, gps, seen_end = 8, 0, 0, False, False
    while pos + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8: pos + 8 + length]
        crc_bytes = data[pos + 8 + length: pos + 12 + length]
        if len(body) != length or len(crc_bytes) != 4:
            raise Broken(f"PNG chunk {kind!r} is cut short")
        if zlib.crc32(kind + body) & 0xFFFFFFFF != struct.unpack(">I", crc_bytes)[0]:
            raise Broken(f"PNG chunk {kind!r} has a bad CRC")
        if kind == b"IHDR":
            width, height = struct.unpack(">II", body[:8])
        elif kind == b"eXIf":
            gps = gps or exif_has_gps(body)
        elif kind in (b"iTXt", b"tEXt") and b"XML:com.adobe.xmp" in body:
            gps = gps or xmp_has_gps(body)
        pos += 12 + length
        if kind == b"IEND":
            seen_end = True
            break
    if not seen_end:
        raise Broken("PNG has no IEND chunk")
    if not width or not height:
        raise Broken("PNG has no IHDR size")
    return width, height, gps


SOF_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def check_jpeg(data: bytes) -> Tuple[int, int, bool]:
    if not data.startswith(b"\xff\xd8"):
        raise Broken("not a JPEG start marker")
    pos, width, height, gps = 2, 0, 0, False
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            raise Broken(f"JPEG marker expected at byte {pos}")
        marker = data[pos + 1]
        if marker == 0xD9:
            break
        if marker == 0xFF:
            pos += 1
            continue
        length = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        segment = data[pos + 4: pos + 2 + length]
        if len(segment) != length - 2:
            raise Broken("JPEG segment is cut short")
        if marker == 0xE1 and segment.startswith(b"Exif\x00\x00"):
            gps = gps or exif_has_gps(segment[6:])
        elif marker == 0xE1 and segment.startswith(b"http://ns.adobe.com/xap/1.0/"):
            gps = gps or xmp_has_gps(segment)
        elif marker in SOF_MARKERS:
            height, width = struct.unpack(">HH", segment[1:5])
        pos += 2 + length
        if marker == 0xDA:  # start of scan: image data runs to EOI
            if not data.rstrip(b"\x00").endswith(b"\xff\xd9"):
                raise Broken("JPEG does not end with EOI (file cut short?)")
            break
    else:
        raise Broken("JPEG ends before an image")
    if not width or not height:
        raise Broken("JPEG has no frame size")
    return width, height, gps


def check_webp(data: bytes) -> Tuple[int, int, bool]:
    if len(data) < 16 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise Broken("not a WebP RIFF header")
    if struct.unpack("<I", data[4:8])[0] + 8 != len(data):
        raise Broken("WebP RIFF size does not match the file size")
    pos, width, height, gps = 12, 0, 0, False
    while pos + 8 <= len(data):
        kind, length = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        body = data[pos + 8: pos + 8 + length]
        if len(body) != length:
            raise Broken(f"WebP chunk {kind!r} is cut short")
        if kind == b"VP8X":
            width = 1 + int.from_bytes(body[4:7], "little")
            height = 1 + int.from_bytes(body[7:10], "little")
        elif kind == b"VP8 " and not width:
            width, height = (struct.unpack("<HH", body[6:10])[0] & 0x3FFF,
                             struct.unpack("<HH", body[6:10])[1] & 0x3FFF)
        elif kind == b"VP8L" and not width:
            bits = int.from_bytes(body[1:5], "little")
            width, height = (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        elif kind == b"EXIF":
            gps = gps or exif_has_gps(body[6:] if body.startswith(b"Exif\x00\x00") else body)
        elif kind == b"XMP ":
            gps = gps or xmp_has_gps(body)
        pos += 8 + length + (length & 1)
    if not width or not height:
        raise Broken("WebP has no image size")
    return width, height, gps


def check_gif(data: bytes) -> Tuple[int, int, bool]:
    if data[:6] not in (b"GIF87a", b"GIF89a"):
        raise Broken("not a GIF header")
    if not data.endswith(b"\x3b"):
        raise Broken("GIF has no trailer (file cut short?)")
    width, height = struct.unpack("<HH", data[6:10])
    return width, height, False


def inspect(data: bytes) -> Tuple[str, int, int, bool]:
    if data.startswith(b"\x89PNG"):
        return ("png",) + check_png(data)
    if data.startswith(b"\xff\xd8"):
        return ("jpeg",) + check_jpeg(data)
    if data[:4] == b"RIFF":
        return ("webp",) + check_webp(data)
    if data[:3] == b"GIF":
        return ("gif",) + check_gif(data)
    raise Broken("unknown image format")


# ---------------------------------------------------------------- run


def load_assets(path: Path) -> Dict[str, dict]:
    try:
        records = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(records, list):
            raise ValueError("assets file must hold a list")
        return {str(r["path"]): r for r in records}
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(f"photo_check: cannot read assets file {path} ({error})")


def check_all(images: Path, assets: Dict[str, dict], min_side: int) -> List[dict]:
    rows: List[dict] = []
    first_by_hash: Dict[str, str] = {}
    for path in sorted(p for p in images.rglob("*") if p.is_file() and p.suffix.lower() in EXTENSIONS):
        rel = str(path.relative_to(images))
        data = path.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        row = {"path": rel, "bytes": len(data), "sha256": sha[:16], "format": "", "width": "",
               "height": "", "problems": []}
        record = assets.get(rel)
        if record is None:
            row["problems"].append("no assets record")
        else:
            if not str(record.get("licence", "")).strip():
                row["problems"].append("assets record has no licence")
            if not str(record.get("source", "")).strip():
                row["problems"].append("assets record has no source")
        try:
            fmt, width, height, gps = inspect(data)
            row.update(format=fmt, width=width, height=height)
            if min(width, height) < min_side:
                row["problems"].append(f"small: {width}x{height} (min side {min_side})")
            if gps:
                row["problems"].append("GPS location in file")
        except Broken as error:
            row["problems"].append(f"does not open: {error}")
        if sha in first_by_hash:
            row["problems"].append(f"duplicate of {first_by_hash[sha]}")
        else:
            first_by_hash[sha] = rel
        rows.append(row)
    return rows


def write_outputs(rows: List[dict], out: Path, report: Path, assets: Dict[str, dict]) -> List[str]:
    out.mkdir(parents=True, exist_ok=True)
    with (out / "photo_check.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["path", "format", "width", "height", "bytes", "sha256", "result", "problems"])
        for r in rows:
            writer.writerow([r["path"], r["format"], r["width"], r["height"], r["bytes"], r["sha256"],
                             "FAIL" if r["problems"] else "PASS", "; ".join(r["problems"])])
    failed = [r for r in rows if r["problems"]]
    kinds: Dict[str, int] = {}
    for r in failed:
        for p in r["problems"]:
            key = p.split(":")[0].split(" of ")[0]
            kinds[key] = kinds.get(key, 0) + 1
    seen = {r["path"] for r in rows}
    lines = [
        "# Photo check",
        "Made by tools/photo_check.py (standard library, pixels not decoded). Rows: tools/out/photo_check.csv.",
        "",
        f"- Images: {len(rows)}. PASS: {len(rows) - len(failed)}. FAIL: {len(failed)}.",
        f"- Assets records with no image file: {len([p for p in assets if p not in seen])}.",
        "",
        "## Problems",
    ]
    lines += [f"- {k}: {n}" for k, n in sorted(kinds.items())] or ["- none"]
    lines += ["", "## First failures"]
    for r in failed[:MAX_REPORT_LINES - len(lines) - 3]:
        lines.append(f"- {r['path']}: {'; '.join(r['problems'])}")
    lines += ["", "A person still looks at every photo before it ships."]
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return lines


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check photos before use.")
    parser.add_argument("--images", required=True, type=Path)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--min-side", type=int, default=600)
    args = parser.parse_args(argv)
    if not args.images.is_dir():
        print(f"photo_check: no such folder {args.images}", file=sys.stderr)
        return 2
    assets = load_assets(args.assets)
    rows = check_all(args.images, assets, args.min_side)
    lines = write_outputs(rows, args.out, args.report, assets)
    print("\n".join(lines[3:5]))
    return 1 if any(r["problems"] for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
