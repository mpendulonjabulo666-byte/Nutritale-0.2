#!/usr/bin/env python3
"""Pull plain text out of a simple PDF. Standard library only, Python 3.9+.

Good enough for Government Gazette PDFs set in Type1 fonts: it inflates
every FlateDecode stream, keeps the ones that draw text (BT ... ET), and
reads the strings shown with Tj, TJ, ' and ". It starts a new line when
the text position moves (Td, TD, T*, Tm). Streams are read in file order,
which is usually page order but is not guaranteed.

Limits: no ToUnicode or custom font encodings, no text inside images
(scanned pages give nothing), no object streams. Check a hit against the
PDF itself before relying on it.

Usage:
    python3 -I tools/pdf_text.py in.pdf out.txt
"""

import re
import sys
import zlib
from pathlib import Path
from typing import List

# Each stream is read with the header of its own object only: from the
# nearest "N G obj" before "stream" up to "stream". Matching "<<...>>" lazily
# from anywhere could start in an earlier object (an image) and skip the text.
OBJ_START = re.compile(rb"\d+\s+\d+\s+obj\b")
STREAM_KEYWORD = re.compile(rb"stream\r?\n")


def streams(data: bytes):
    """Yield (header, raw body) for each stream object."""
    for match in STREAM_KEYWORD.finditer(data):
        if data[match.start() - 3:match.start()] == b"end":
            continue
        starts = [m.end() for m in OBJ_START.finditer(data, max(0, match.start() - 4096), match.start())]
        if not starts:
            continue
        header = data[starts[-1]:match.start()]
        end = data.find(b"endstream", match.end())
        if end < 0:
            continue
        yield header, data[match.end():end]


TOKEN = re.compile(
    rb"\((?:\\.|[^\\)])*\)"           # literal string (one level; nested parens handled below)
    rb"|<[0-9A-Fa-f\s]*>"             # hex string
    rb"|\[|\]"                        # array brackets
    rb"|-?\d*\.?\d+"                  # number
    rb"|/[^\s/\[\]()<>]+"             # name
    rb"|[A-Za-z'\"*]+"                # operator
)
ESCAPES = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f",
           b"(": b"(", b")": b")", b"\\": b"\\"}


def literal(raw: bytes) -> str:
    body = raw[1:-1]
    out = bytearray()
    i = 0
    while i < len(body):
        ch = body[i:i + 1]
        if ch == b"\\" and i + 1 < len(body):
            nxt = body[i + 1:i + 2]
            if nxt in ESCAPES:
                out += ESCAPES[nxt]
                i += 2
                continue
            octal = re.match(rb"[0-7]{1,3}", body[i + 1:i + 4])
            if octal:
                out.append(int(octal.group(0), 8) & 0xFF)
                i += 1 + len(octal.group(0))
                continue
            if nxt in (b"\n", b"\r"):
                i += 2
                continue
            i += 1
            continue
        out += ch
        i += 1
    return out.decode("cp1252", errors="replace")


def hexstring(raw: bytes) -> str:
    digits = re.sub(rb"\s", b"", raw[1:-1])
    if len(digits) % 2:
        digits += b"0"
    return bytes.fromhex(digits.decode()).decode("cp1252", errors="replace")


def text_from_content(content: bytes) -> str:
    lines: List[str] = []
    current: List[str] = []
    in_array = False
    array_parts: List[str] = []
    operands: List[str] = []
    for match in TOKEN.finditer(content):
        tok = match.group(0)
        if tok.startswith(b"("):
            (array_parts if in_array else operands).append(literal(tok))
        elif tok.startswith(b"<"):
            (array_parts if in_array else operands).append(hexstring(tok))
        elif tok == b"[":
            in_array, array_parts = True, []
        elif tok == b"]":
            in_array = False
            operands.append("".join(array_parts))
        elif in_array:
            # a large negative kern inside TJ usually means a word space
            try:
                if float(tok) < -200:
                    array_parts.append(" ")
            except ValueError:
                pass
        elif tok in (b"Tj", b"TJ"):
            current.extend(operands)
            operands = []
        elif tok in (b"'", b'"'):
            lines.append("".join(current))
            current = list(operands[-1:])
            operands = []
        elif tok in (b"Td", b"TD", b"T*", b"Tm", b"ET"):
            if current:
                lines.append("".join(current))
                current = []
            operands = []
        elif re.fullmatch(rb"[A-Za-z*]+", tok):
            operands = []
    if current:
        lines.append("".join(current))
    return "\n".join(line.rstrip() for line in lines if line.strip())


def pdf_text(data: bytes) -> str:
    chunks: List[str] = []
    for header, body in streams(data):
        if b"/Image" in header or b"/FlateDecode" not in header:
            continue
        try:
            # decompressobj ignores the line break (if any) before "endstream"
            content = zlib.decompressobj().decompress(body)
        except zlib.error:
            continue
        if b"BT" not in content or b"ET" not in content:
            continue
        text = text_from_content(content)
        if text:
            chunks.append(text)
    return "\n\n".join(chunks)


def main(argv: List[str]) -> int:
    if len(argv) != 3:
        print(__doc__.strip().splitlines()[-1].strip(), file=sys.stderr)
        return 2
    text = pdf_text(Path(argv[1]).read_bytes())
    Path(argv[2]).write_text(text + "\n", encoding="utf-8")
    print(f"pdf_text: {len(text.splitlines())} lines, {len(text)} characters -> {argv[2]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
