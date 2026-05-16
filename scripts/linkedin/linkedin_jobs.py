#!/usr/bin/env python3
"""
linkedin_jobs.py — LinkedIn guest jobs API scraper.

Usage:
    python linkedin_jobs.py \
        --keywords "AI agent engineer" \
        --location "Singapore" \
        --max-pages 4 \
        --tpr r604800 \
        --out jobs.json

Proxy (recommended for cloud / heavy use):
    export SCRAPER_PROXY="https://api.scraperapi.com?api_key=XXX&url={url}"
    # or for ScrapFly / BrightData-style raw HTTP(S) proxies:
    export HTTP_PROXY=... HTTPS_PROXY=...

Docs on filters:
    f_TPR   time posted: r86400 (24h), r604800 (7d), r2592000 (30d)
    f_E     experience:  1 internship, 2 entry, 3 associate, 4 mid-senior, 5 director, 6 exec
    f_JT    job type:    F full-time, P part-time, C contract, T temp, I internship
    f_WT    workplace:   1 on-site, 2 remote, 3 hybrid
    start   pagination:  0, 25, 50, ...
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
import re
import sys
import time
from dataclasses import dataclass, asdict, field
from typing import Optional
from urllib.parse import quote, urlencode

import requests
from bs4 import BeautifulSoup

SEARCH_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
DETAIL_URL = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{}"

USER_AGENTS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
]


@dataclass
class Job:
    id: str
    title: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None
    link: Optional[str] = None
    posted_at: Optional[str] = None
    # enriched from detail fetch
    description: Optional[str] = None
    seniority: Optional[str] = None
    employment_type: Optional[str] = None
    job_function: Optional[str] = None
    industries: Optional[str] = None
    salary_raw: Optional[str] = None
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    salary_currency: Optional[str] = None
    salary_period: Optional[str] = None  # monthly, yearly, hourly
    applicants: Optional[str] = None


class LinkedInScraper:
    def __init__(
        self,
        proxy_template: Optional[str] = None,
        min_delay: float = 2.0,
        max_delay: float = 5.0,
        timeout: int = 20,
        max_retries: int = 3,
    ):
        # proxy_template: e.g. "https://api.scraperapi.com?api_key=KEY&url={url}"
        # When set, every outbound URL is wrapped inside this template.
        # If None, the session falls back to env HTTP_PROXY / HTTPS_PROXY.
        self.proxy_template = proxy_template or os.getenv("SCRAPER_PROXY")
        self.min_delay = min_delay
        self.max_delay = max_delay
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = requests.Session()

    def _headers(self) -> dict:
        return {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Referer": "https://www.linkedin.com/jobs/search",
            "Connection": "keep-alive",
        }

    def _get(self, url: str) -> Optional[requests.Response]:
        target = self.proxy_template.replace("{url}", quote(url, safe="")) if self.proxy_template else url
        for attempt in range(1, self.max_retries + 1):
            try:
                resp = self.session.get(target, headers=self._headers(), timeout=self.timeout)
                if resp.status_code == 200:
                    return resp
                if resp.status_code in (429, 403):
                    wait = (2 ** attempt) + random.random()
                    print(f"    ! {resp.status_code} on attempt {attempt}, backing off {wait:.1f}s", file=sys.stderr)
                    time.sleep(wait)
                    continue
                if resp.status_code == 404:
                    return None
                print(f"    ! unexpected {resp.status_code}", file=sys.stderr)
                return None
            except requests.RequestException as e:
                print(f"    ! request error on attempt {attempt}: {e}", file=sys.stderr)
                time.sleep(2 ** attempt)
        return None

    def _sleep(self):
        time.sleep(random.uniform(self.min_delay, self.max_delay))

    # ---------- search ----------

    def search(
        self,
        keywords: str,
        location: str,
        start: int = 0,
        f_TPR: Optional[str] = None,
        f_E: Optional[str] = None,
        f_JT: Optional[str] = None,
        f_WT: Optional[str] = None,
    ) -> list[Job]:
        params = {"keywords": keywords, "location": location, "start": start}
        if f_TPR: params["f_TPR"] = f_TPR
        if f_E:   params["f_E"]   = f_E
        if f_JT:  params["f_JT"]  = f_JT
        if f_WT:  params["f_WT"]  = f_WT
        url = f"{SEARCH_URL}?{urlencode(params)}"
        resp = self._get(url)
        if not resp:
            return []
        return self._parse_search(resp.text)

    @staticmethod
    def _parse_search(html: str) -> list[Job]:
        soup = BeautifulSoup(html, "html.parser")
        jobs: list[Job] = []
        # Each job is wrapped in <li> with a base-card div holding data-entity-urn
        for li in soup.find_all("li"):
            card = li.find("div", {"data-entity-urn": True})
            if not card:
                continue
            urn = card.get("data-entity-urn", "")
            job_id = urn.split(":")[-1] if urn else ""
            if not job_id:
                continue

            title_el = li.find("h3", class_=re.compile("base-search-card__title|job-search-card__title"))
            title = title_el.get_text(strip=True) if title_el else None

            company_el = li.find("h4", class_=re.compile("base-search-card__subtitle|job-search-card__subtitle"))
            if company_el:
                a = company_el.find("a")
                company = (a.get_text(strip=True) if a else company_el.get_text(strip=True))
            else:
                company = None

            loc_el = li.find("span", class_=re.compile("job-search-card__location"))
            location = loc_el.get_text(strip=True) if loc_el else None

            link_el = li.find("a", class_=re.compile("base-card__full-link|base-search-card__link"))
            link = link_el.get("href", "").split("?")[0] if link_el else None

            time_el = li.find("time")
            posted = time_el.get("datetime") if time_el and time_el.has_attr("datetime") else None

            jobs.append(Job(
                id=job_id, title=title, company=company,
                location=location, link=link, posted_at=posted,
            ))
        return jobs

    # ---------- detail ----------

    def fetch_detail(self, job: Job) -> Job:
        resp = self._get(DETAIL_URL.format(job.id))
        if not resp:
            return job
        self._parse_detail(resp.text, job)
        return job

    @staticmethod
    def _parse_detail(html: str, job: Job) -> None:
        soup = BeautifulSoup(html, "html.parser")

        desc_el = soup.find("div", class_=re.compile("show-more-less-html__markup|description__text"))
        if desc_el:
            job.description = desc_el.get_text(" ", strip=True)

        # Criteria list: seniority, employment type, job function, industries
        criteria = {}
        for item in soup.find_all("li", class_=re.compile("description__job-criteria-item")):
            h = item.find("h3")
            s = item.find("span")
            if h and s:
                criteria[h.get_text(strip=True).lower()] = s.get_text(strip=True)
        job.seniority       = criteria.get("seniority level")
        job.employment_type = criteria.get("employment type")
        job.job_function    = criteria.get("job function")
        job.industries      = criteria.get("industries")

        # Salary (rare on LinkedIn SG but parse if present)
        sal_el = soup.find("div", class_=re.compile("compensation__salary|salary"))
        if sal_el:
            job.salary_raw = sal_el.get_text(" ", strip=True)
            _parse_salary(job)

        # Applicants count
        app_el = soup.find("span", class_=re.compile("num-applicants__caption"))
        if not app_el:
            app_el = soup.find("figcaption", class_=re.compile("num-applicants"))
        if app_el:
            job.applicants = app_el.get_text(" ", strip=True)

    # ---------- orchestration ----------

    def scrape(
        self,
        keywords: str,
        location: str,
        max_pages: int = 4,
        enrich: bool = True,
        **filters,
    ) -> list[Job]:
        seen: dict[str, Job] = {}
        for page in range(max_pages):
            start = page * 25
            print(f"[search] page={page} start={start} kw='{keywords}' loc='{location}'", file=sys.stderr)
            batch = self.search(keywords, location, start=start, **filters)
            print(f"         found {len(batch)}", file=sys.stderr)
            if not batch:
                break
            for j in batch:
                if j.id not in seen:
                    seen[j.id] = j
            self._sleep()
            if len(batch) < 10:   # likely last page
                break

        jobs = list(seen.values())
        if not enrich:
            return jobs

        print(f"[detail] enriching {len(jobs)} jobs...", file=sys.stderr)
        for i, j in enumerate(jobs, 1):
            print(f"  [{i}/{len(jobs)}] {j.title} @ {j.company}", file=sys.stderr)
            self.fetch_detail(j)
            self._sleep()
        return jobs


# ---------- salary parsing ----------

SALARY_RE = re.compile(
    r"(?P<cur>S?\$|SGD|USD|MYR|RM|EUR|GBP|£|€)\s*"
    r"(?P<min>[\d,]+(?:\.\d+)?)\s*"
    r"(?:[-–to]+\s*(?:S?\$|SGD|USD|MYR|RM|EUR|GBP|£|€)?\s*(?P<max>[\d,]+(?:\.\d+)?))?"
    r"\s*(?P<period>/?\s*(?:per\s+)?(?:hr|hour|mo|month|yr|year|annum))?",
    re.IGNORECASE,
)

CUR_MAP = {
    "S$": "SGD", "SGD": "SGD",
    "$": "USD", "USD": "USD",
    "RM": "MYR", "MYR": "MYR",
    "£": "GBP", "GBP": "GBP",
    "€": "EUR", "EUR": "EUR",
}

def _parse_salary(job: Job) -> None:
    if not job.salary_raw:
        return
    m = SALARY_RE.search(job.salary_raw)
    if not m:
        return
    job.salary_currency = CUR_MAP.get(m.group("cur").strip().upper().replace(" ", ""), m.group("cur"))
    try:
        job.salary_min = float(m.group("min").replace(",", ""))
        if m.group("max"):
            job.salary_max = float(m.group("max").replace(",", ""))
    except (TypeError, ValueError):
        pass
    period = (m.group("period") or "").lower()
    if "hr" in period or "hour" in period:
        job.salary_period = "hourly"
    elif "mo" in period or "month" in period:
        job.salary_period = "monthly"
    elif "yr" in period or "year" in period or "annum" in period:
        job.salary_period = "yearly"


# ---------- output ----------

def write_json(path: str, jobs: list[Job]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump([asdict(j) for j in jobs], f, indent=2, ensure_ascii=False)

def write_csv(path: str, jobs: list[Job]) -> None:
    if not jobs:
        return
    fields = list(asdict(jobs[0]).keys())
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for j in jobs:
            row = asdict(j)
            if row.get("description"):
                row["description"] = row["description"][:500]  # keep CSV sane
            w.writerow(row)


# ---------- cli ----------

def main():
    p = argparse.ArgumentParser(description="LinkedIn guest-API job scraper")
    p.add_argument("--keywords", required=True, help="e.g. 'AI agent engineer'")
    p.add_argument("--location", required=True, help="e.g. 'Singapore'")
    p.add_argument("--max-pages", type=int, default=4, help="pages of 25 results each (default 4 = 100 jobs)")
    p.add_argument("--tpr", help="time posted: r86400 | r604800 | r2592000")
    p.add_argument("--experience", help="f_E: 2=entry 3=assoc 4=mid-senior 5=director")
    p.add_argument("--job-type", help="f_JT: F=full-time C=contract P=part-time")
    p.add_argument("--workplace", help="f_WT: 1=onsite 2=remote 3=hybrid")
    p.add_argument("--no-enrich", action="store_true", help="skip per-job detail fetches (faster)")
    p.add_argument("--out", default="jobs.json", help="output path (.json or .csv)")
    p.add_argument("--csv", action="store_true", help="also write a .csv alongside")
    p.add_argument("--proxy", help="proxy URL template with {url} placeholder. Overrides SCRAPER_PROXY env.")
    p.add_argument("--min-delay", type=float, default=2.0)
    p.add_argument("--max-delay", type=float, default=5.0)
    args = p.parse_args()

    scraper = LinkedInScraper(
        proxy_template=args.proxy,
        min_delay=args.min_delay,
        max_delay=args.max_delay,
    )

    jobs = scraper.scrape(
        keywords=args.keywords,
        location=args.location,
        max_pages=args.max_pages,
        enrich=not args.no_enrich,
        f_TPR=args.tpr,
        f_E=args.experience,
        f_JT=args.job_type,
        f_WT=args.workplace,
    )

    print(f"\nScraped {len(jobs)} unique jobs")

    if args.out.endswith(".csv"):
        write_csv(args.out, jobs)
    else:
        write_json(args.out, jobs)
    if args.csv and not args.out.endswith(".csv"):
        write_csv(args.out.rsplit(".", 1)[0] + ".csv", jobs)

    # Console preview: jobs that likely meet a salary floor (if parsed) or all if none
    print("\nTop 10 (most recent first):")
    for j in jobs[:10]:
        sal = ""
        if j.salary_min:
            sal = f" [{j.salary_currency} {j.salary_min:g}"
            if j.salary_max:
                sal += f"-{j.salary_max:g}"
            sal += f" {j.salary_period or ''}]"
        print(f"  • {j.title} @ {j.company} — {j.location}{sal}")
        if j.link:
            print(f"    {j.link}")


if __name__ == "__main__":
    main()
