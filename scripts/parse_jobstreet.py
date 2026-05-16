"""Parse a JobStreet search-results snapshot (from `browse snapshot`) into structured listings.

Input: JSON file with `tree`, `urlMap` keys.
Output: list of dicts with title, company, location, salary, work_type, posted, bullets, url, ref.

Source-specific to JobStreet (my.jobstreet.com). The accessibility-tree shape this
parses is what `browse snapshot` emits; if JobStreet ships a markup change and you
get 0 listings, the heuristics in this file are what to update.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path


def parse_snapshot(snapshot_path: str | Path) -> list[dict]:
    obj = json.load(open(snapshot_path))
    tree: str = obj.get("tree", "")
    url_map: dict[str, str] = obj.get("urlMap", {})
    lines = tree.split("\n")

    def parse_line(s: str) -> tuple[str | None, str]:
        m = re.match(r"\s*\[(\d+-\d+)\]\s+(.*)", s)
        if not m:
            return None, s.strip()
        return m.group(1), m.group(2).strip()

    parsed = [parse_line(l) for l in lines]

    listings: list[dict] = []
    n = len(parsed)

    for i, (ref, body) in enumerate(parsed):
        if not body.startswith("article: "):
            continue
        title = body[len("article: ") :].strip()

        url = None
        for j in range(i + 1, min(i + 6, n)):
            r, b = parsed[j]
            if r and (b == "link" or b.startswith("link:")) and r in url_map:
                u = url_map[r]
                if "/job/" in u:
                    url = u
                    break

        end = n
        for j in range(i + 1, min(i + 120, n)):
            if parsed[j][1].startswith("article: "):
                end = j
                break

        window = parsed[i + 1 : end]

        static_texts: list[tuple[str | None, str]] = []
        for r, b in window:
            if b.startswith("StaticText: "):
                static_texts.append((r, b[len("StaticText: ") :].strip()))

        company = None
        location_parts: list[str] = []
        work_arrangement = None
        work_type = None
        salary = None
        posted = None
        bullets: list[str] = []
        sub_classification = None
        classification = None
        applicant_signals: list[str] = []

        at_idx = None
        for k, (_, t) in enumerate(static_texts):
            if t == "at":
                at_idx = k
                break
        if at_idx is not None and at_idx + 1 < len(static_texts):
            company = static_texts[at_idx + 1][1]

        for k, (_, t) in enumerate(static_texts):
            tl = t.lower()
            if t.startswith("RM ") and ("per month" in tl or "per hour" in tl or "per annum" in tl or "per year" in tl):
                salary = t
            elif t.startswith("This is a "):
                m = re.match(r"This is a (.+?) job", t)
                if m:
                    work_type = m.group(1)
            elif re.match(r"^\d+[dwhm] ago$", t) or t.lower().startswith("listed "):
                if not posted:
                    posted = t
            elif t in {"Hybrid", "Remote", "On-site"}:
                work_arrangement = t
            elif t.startswith("subClassification:"):
                sub_classification = t.split(":", 1)[1].strip()
            elif t.startswith("classification:") or t.startswith("(Information") or "& Communication Technology" in t:
                classification = t
            elif t in {"New to you", "Strong applicant", "New", "Featured"}:
                applicant_signals.append(t)

        loc_keywords = [
            "Kuala Lumpur", "Selangor", "Petaling Jaya", "Subang", "Cyberjaya",
            "Putrajaya", "Shah Alam", "Klang", "Cheras", "Bangsar", "Mont Kiara",
            "KL Sentral", "Bukit Bintang", "Penang", "Johor", "Malaysia",
        ]
        for _, t in static_texts:
            if any(k in t for k in loc_keywords) and t not in location_parts:
                location_parts.append(t)

        used = {company, salary, posted, work_type}
        for _, t in static_texts:
            if t in used:
                continue
            if t in {"at", "Hybrid", "Remote", "On-site", "(", ")", ","}:
                continue
            if t in applicant_signals:
                continue
            if t.startswith("This is a ") or t.startswith("RM ") or t.startswith("subClassification:") or t.startswith("classification:"):
                continue
            if re.match(r"^\d+[dwhm] ago$", t) or t.lower().startswith("listed "):
                continue
            if any(k in t for k in loc_keywords):
                continue
            if len(t) < 12 or len(t) > 240:
                continue
            bullets.append(t)
            if len(bullets) >= 5:
                break

        listings.append({
            "ref": ref,
            "title": title,
            "company": company,
            "location": " / ".join(location_parts) if location_parts else None,
            "work_arrangement": work_arrangement,
            "work_type": work_type,
            "salary": salary,
            "posted": posted,
            "applicant_signals": applicant_signals,
            "bullets": bullets,
            "sub_classification": sub_classification,
            "classification": classification,
            "url": url,
            "source": "jobstreet",
        })

    return listings


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("usage: parse_jobstreet.py <snapshot.json> [out.json]", file=sys.stderr)
        return 1
    snap = argv[1]
    out = argv[2] if len(argv) > 2 else None
    listings = parse_snapshot(snap)
    payload = json.dumps(listings, indent=2, ensure_ascii=False)
    if out:
        Path(out).write_text(payload)
        print(f"wrote {len(listings)} listings → {out}")
    else:
        print(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
