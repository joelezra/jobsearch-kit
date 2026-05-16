"""Adapter: LinkedIn jobs.json -> shortlist/raw.json (the schema score.py expects).

Lets the LinkedIn source feed the same scoring/tiering pipeline as JobStreet.

Usage:
    python scripts/linkedin/to_raw.py jobs.json [jobs2.json ...]

Merges + dedupes by job id, maps LinkedIn fields onto the JobStreet listing
schema, and APPENDS to shortlist/raw.json (so you can mix sources before
running score.py). Pass --replace to overwrite instead of append.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "shortlist" / "raw.json"


def salary_string(j: dict) -> str | None:
    raw = j.get("salary_raw")
    if raw:
        per = j.get("salary_period")
        if per == "monthly" and "month" not in raw.lower():
            raw += " per month"
        return raw
    return None


def to_listing(j: dict) -> dict:
    desc = j.get("description") or ""
    bullets = [b.strip() for b in desc.split(". ") if 12 <= len(b.strip()) <= 240][:5]
    return {
        "ref": j.get("id"),
        "title": j.get("title"),
        "company": j.get("company"),
        "location": j.get("location"),
        "work_arrangement": None,  # LinkedIn guest API rarely exposes this cleanly
        "work_type": j.get("employment_type"),
        "salary": salary_string(j),
        "posted": j.get("posted_at"),
        "applicant_signals": [j["applicants"]] if j.get("applicants") else [],
        "bullets": bullets or ([desc[:240]] if desc else []),
        "sub_classification": j.get("job_function"),
        "classification": j.get("industries"),
        "url": j.get("link"),
        "jd_text": desc,                 # full text already present — fetch_jds reuses it
        "seniority": j.get("seniority"),
        "source": "linkedin",
        "matched_queries": [],
    }


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    replace = "--replace" in argv
    if not args:
        print("usage: to_raw.py <jobs.json> [more.json ...] [--replace]", file=sys.stderr)
        return 1

    merged: dict[str, dict] = {}
    if not replace and RAW.exists():
        for it in json.load(open(RAW)):
            key = (it.get("url") or it.get("ref") or "").split("#")[0]
            if key:
                merged[key] = it

    added = 0
    for path in args:
        for j in json.load(open(path)):
            listing = to_listing(j)
            key = (listing.get("url") or str(listing.get("ref")) or "").split("#")[0]
            if not key:
                continue
            if key not in merged:
                added += 1
            merged[key] = listing

    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_text(json.dumps(list(merged.values()), indent=2, ensure_ascii=False))
    print(f"+{added} new -> {RAW} ({len(merged)} total, replace={replace})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
