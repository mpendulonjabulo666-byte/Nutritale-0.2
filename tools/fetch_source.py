#!/usr/bin/env python3
"""Fetch one public document politely and record where it came from.

Owner's rules (14 Dec 2026): read robots.txt first, no logins, a polite
rate, and record the address, date and hash of everything fetched.

For each URL the script:
1. reads the site's robots.txt and refuses if it disallows the path;
2. waits at least --delay seconds (or the site's Crawl-delay, if larger)
   between requests to the same site;
3. downloads the file (no cookies, no login, a plain User-Agent);
4. saves it under --out and appends a record to --out/manifest.json:
   url, final url, date fetched (UTC), HTTP status, content type, size,
   sha256 and the robots.txt verdict.

Standard library only, Python 3.9+. It never sends a key, password or ID.

Usage:
    python3 -I tools/fetch_source.py --out tools/out/sources \
        --name gn3320.pdf https://www.gov.za/.../gon3320.pdf
"""

import argparse
import datetime
import hashlib
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from pathlib import Path
from typing import Dict, Optional

USER_AGENT = "nutritale-source-check/0.1 (one-off document fetch)"
MAX_BYTES = 50 * 1024 * 1024
_last_request: Dict[str, float] = {}


def _open(url: str, timeout: int):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(request, timeout=timeout)


def _wait(host: str, delay: float) -> None:
    last = _last_request.get(host)
    if last is not None:
        remaining = delay - (time.monotonic() - last)
        if remaining > 0:
            time.sleep(remaining)
    _last_request[host] = time.monotonic()


def robots_verdict(url: str, delay: float, timeout: int) -> Dict[str, object]:
    """Read robots.txt for the URL's site. Returns the verdict and crawl delay."""
    parts = urllib.parse.urlsplit(url)
    robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
    parser = urllib.robotparser.RobotFileParser()
    _wait(parts.netloc, delay)
    try:
        with _open(robots_url, timeout) as response:
            text = response.read(1024 * 1024).decode("utf-8", errors="replace")
        parser.parse(text.splitlines())
        allowed = parser.can_fetch(USER_AGENT, url)
        crawl_delay = parser.crawl_delay(USER_AGENT)
        return {"robots_url": robots_url, "robots_found": True, "allowed": allowed,
                "crawl_delay": crawl_delay, "robots_sha256": hashlib.sha256(text.encode()).hexdigest()}
    except urllib.error.HTTPError as error:
        # RFC 9309: a 4xx robots.txt means no restrictions; 5xx means assume disallowed.
        allowed = 400 <= error.code < 500
        return {"robots_url": robots_url, "robots_found": False, "allowed": allowed,
                "crawl_delay": None, "robots_status": error.code}


def fetch(url: str, out_dir: Path, name: str, delay: float, timeout: int) -> Dict[str, object]:
    if urllib.parse.urlsplit(url).scheme != "https":
        raise ValueError(f"only https URLs are fetched: {url}")
    if "/" in name or name.startswith("."):
        raise ValueError(f"bad file name: {name}")
    robots = robots_verdict(url, delay, timeout)
    record: Dict[str, object] = {"url": url, "name": name, **robots}
    if not robots["allowed"]:
        record["result"] = "refused: robots.txt disallows this path"
        return record
    host = urllib.parse.urlsplit(url).netloc
    wait_for = max(delay, float(robots.get("crawl_delay") or 0))
    _wait(host, wait_for)
    record["fetched_at_utc"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with _open(url, timeout) as response:
        data = response.read(MAX_BYTES + 1)
        record["final_url"] = response.geturl()
        record["http_status"] = response.status
        record["content_type"] = response.headers.get("Content-Type", "")
        record["last_modified"] = response.headers.get("Last-Modified", "")
    if len(data) > MAX_BYTES:
        record["result"] = f"refused: larger than {MAX_BYTES} bytes"
        return record
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / name).write_bytes(data)
    record["bytes"] = len(data)
    record["sha256"] = hashlib.sha256(data).hexdigest()
    record["result"] = "saved"
    return record


def append_manifest(out_dir: Path, record: Dict[str, object]) -> None:
    manifest = out_dir / "manifest.json"
    records = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else []
    records.append(record)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch one public document politely.")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--name", required=True, help="file name to save as")
    parser.add_argument("--delay", type=float, default=5.0, help="seconds between requests to one site")
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("url")
    args = parser.parse_args(argv)
    try:
        record = fetch(args.url, args.out, args.name, args.delay, args.timeout)
    except (ValueError, urllib.error.URLError, OSError) as error:
        print(f"fetch_source: {error}", file=sys.stderr)
        return 2
    append_manifest(args.out, record)
    print(f"fetch_source: {record['result']}: {args.name} "
          f"robots_allowed={record['allowed']} sha256={str(record.get('sha256', '-'))[:16]} "
          f"bytes={record.get('bytes', '-')}")
    return 0 if record["result"] == "saved" else 3


if __name__ == "__main__":
    sys.exit(main())
