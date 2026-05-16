"""Drive the `browse` CLI across criteria.yaml queries, snapshot each page, parse.

Uses Browserbase's `browse` CLI against your *local* logged-in Chrome
(`browse env local --auto-connect`), so JobStreet sees a normal session.

Outputs:
  shortlist/raw/<slug>__p<n>.snap.json    raw snapshots (for re-parse)
  shortlist/raw/<slug>__p<n>.parsed.json  structured listings per page
  shortlist/raw.json                       merged + deduped (key=url) across queries
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

from _common import ROOT, load_criteria
from parse_jobstreet import parse_snapshot

RAW = ROOT / "shortlist" / "raw"
RAW.mkdir(parents=True, exist_ok=True)


def slugify(q: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", q.lower()).strip("-")


def browse(*args: str) -> str:
    r = subprocess.run(["browse", *args], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        sys.stderr.write(f"browse {args} failed: {r.stderr[:400]}\n")
    return r.stdout


def url_for(query: str, location: str, page: int) -> str:
    kw = query.strip().replace(" ", "-")
    loc = location.strip().replace(" ", "-")
    base = f"https://my.jobstreet.com/{kw}-jobs/in-{loc}"
    return base if page == 1 else f"{base}?page={page}"


def fetch_page(query: str, location: str, page: int) -> list[dict]:
    url = url_for(query, location, page)
    slug = slugify(query)
    snap_path = RAW / f"{slug}__p{page}.snap.json"
    parsed_path = RAW / f"{slug}__p{page}.parsed.json"

    print(f"[fetch] {url}", flush=True)
    browse("open", url)
    time.sleep(3.5)  # let lazy-loaded cards hydrate
    raw = browse("snapshot")
    try:
        json.loads(raw)
    except Exception:
        sys.stderr.write(f"  snapshot non-JSON on {url} (len={len(raw)})\n")
        return []
    snap_path.write_text(raw)
    listings = parse_snapshot(snap_path)
    parsed_path.write_text(json.dumps(listings, indent=2, ensure_ascii=False))
    print(f"  -> {len(listings)} listings", flush=True)
    return listings


def main() -> int:
    criteria = load_criteria()
    queries = criteria.get("queries_to_run", [])
    if not queries:
        raise SystemExit("criteria.yaml has no queries_to_run")
    location_default = (criteria.get("location") or {}).get("city") or "Kuala Lumpur"
    pages_per_query = int(criteria.get("pages_per_query", 2))

    # Markers used to split "Title Location" query strings into (title, location).
    loc_markers = criteria.get(
        "location_markers",
        [" Kuala Lumpur", " Malaysia", " Selangor", " Singapore", " Remote", " KL"],
    )

    merged: dict[str, dict] = {}

    for raw_q in queries:
        q, loc = raw_q, location_default
        for marker in loc_markers:
            if raw_q.endswith(marker):
                q = raw_q[: -len(marker)].strip()
                loc = marker.strip()
                break
        for p in range(1, pages_per_query + 1):
            for item in fetch_page(q, loc, p):
                u = (item.get("url") or "").split("#")[0]
                if not u:
                    continue
                if u in merged:
                    merged[u]["matched_queries"].append(raw_q)
                else:
                    item["matched_queries"] = [raw_q]
                    merged[u] = item

    out = ROOT / "shortlist" / "raw.json"
    out.write_text(json.dumps(list(merged.values()), indent=2, ensure_ascii=False))
    print(f"\ndone. {len(merged)} unique listings -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
