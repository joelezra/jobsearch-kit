#!/usr/bin/env python3
"""
filter_jobs.py — slice a jobs.json output from linkedin_jobs.py.

Examples:
    # Agent/LLM jobs in the description, min 6k SGD monthly if salary present
    python filter_jobs.py jobs.json \
        --include "agent|LLM|multi-agent|agentic" \
        --exclude "intern|internship" \
        --min-salary-monthly-sgd 6000 \
        --keep-unknown-salary

    # Pretty markdown table for review
    python filter_jobs.py jobs.json --format md > shortlist.md
"""
import argparse
import json
import re
import sys


# Rough monthly-equivalent conversion. Currency conversion is skipped — we
# filter on raw SGD only here. If salary_period is missing, we keep (or drop
# via --keep-unknown-salary).
PERIOD_TO_MONTHLY = {
    "monthly": 1.0,
    "yearly": 1 / 12,
    "hourly": 160.0,  # ~40h/wk
}


def monthly_sgd(job: dict) -> float | None:
    if job.get("salary_currency") != "SGD":
        return None
    mn = job.get("salary_min")
    per = job.get("salary_period")
    if not mn or per not in PERIOD_TO_MONTHLY:
        return None
    return mn * PERIOD_TO_MONTHLY[per]


def matches(job: dict, include_re, exclude_re) -> bool:
    haystack = " ".join(filter(None, [
        job.get("title"), job.get("description"), job.get("job_function")
    ])).lower()
    if include_re and not include_re.search(haystack):
        return False
    if exclude_re and exclude_re.search(haystack):
        return False
    return True


def main():
    p = argparse.ArgumentParser()
    p.add_argument("path", help="jobs.json")
    p.add_argument("--include", help="regex that must appear in title/description")
    p.add_argument("--exclude", help="regex that must NOT appear")
    p.add_argument("--min-salary-monthly-sgd", type=float,
                   help="minimum monthly SGD (applied when salary is parseable)")
    p.add_argument("--keep-unknown-salary", action="store_true",
                   help="keep jobs whose salary can't be parsed (default: drop when filter set)")
    p.add_argument("--format", choices=["json", "md", "tsv"], default="md")
    args = p.parse_args()

    with open(args.path, encoding="utf-8") as f:
        jobs = json.load(f)

    inc = re.compile(args.include, re.IGNORECASE) if args.include else None
    exc = re.compile(args.exclude, re.IGNORECASE) if args.exclude else None

    out = []
    for j in jobs:
        if not matches(j, inc, exc):
            continue
        if args.min_salary_monthly_sgd is not None:
            m = monthly_sgd(j)
            if m is None:
                if not args.keep_unknown_salary:
                    continue
            elif m < args.min_salary_monthly_sgd:
                continue
        out.append(j)

    if args.format == "json":
        json.dump(out, sys.stdout, indent=2, ensure_ascii=False)
    elif args.format == "tsv":
        for j in out:
            print("\t".join([
                j.get("title") or "",
                j.get("company") or "",
                j.get("location") or "",
                j.get("salary_raw") or "",
                j.get("link") or "",
            ]))
    else:  # md
        print(f"# Shortlist ({len(out)} / {len(jobs)})\n")
        print("| Title | Company | Location | Salary | Seniority | Link |")
        print("|---|---|---|---|---|---|")
        for j in out:
            row = [
                (j.get("title") or "").replace("|", "\\|"),
                (j.get("company") or "").replace("|", "\\|"),
                (j.get("location") or "").replace("|", "\\|"),
                (j.get("salary_raw") or "—").replace("|", "\\|"),
                (j.get("seniority") or "—"),
                f"[link]({j.get('link')})" if j.get("link") else "—",
            ]
            print("| " + " | ".join(row) + " |")


if __name__ == "__main__":
    main()
