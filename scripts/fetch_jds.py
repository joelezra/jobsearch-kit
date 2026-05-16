"""For each top-N scored JobStreet listing, open the detail page and pull the full JD.

Writes shortlist/job_<id>.md per job with full JD + a JD-level re-score.
LinkedIn rows already carry full descriptions (to_raw.py keeps them), so this
only deep-fetches JobStreet listings; LinkedIn rows are written from raw data.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time

from _common import ROOT, load_criteria, stack_keywords

SCORED = ROOT / "shortlist" / "scored.json"
SHORTLIST = ROOT / "shortlist"
JD_DUMP = SHORTLIST / "jds.json"


def browse_run(*args: str, timeout: int = 60) -> str:
    r = subprocess.run(["browse", *args], capture_output=True, text=True, timeout=timeout)
    return r.stdout


def extract_text(stdout: str) -> str:
    try:
        return json.loads(stdout).get("text", "") or ""
    except Exception:
        return ""


def job_id_from_url(url: str) -> str:
    m = re.search(r"/job/(\d+)", url) or re.search(r"/jobs/view/(\d+)", url) or re.search(r"(\d{6,})", url)
    return m.group(1) if m else "unknown"


def fetch_one_jobstreet(j: dict) -> dict:
    url = j["url"].split("#")[0]
    jid = job_id_from_url(url)
    print(f"[{jid}] {j['title'][:60]}", flush=True)
    browse_run("open", url)
    time.sleep(2.5)
    browse_run("wait", "load", timeout=30)
    time.sleep(1.0)
    jd_text = extract_text(browse_run("get", "text", "[data-automation='jobAdDetails']"))
    company = extract_text(browse_run("get", "text", "[data-automation='advertiser-name']"))
    work_type = extract_text(browse_run("get", "text", "[data-automation='job-detail-work-type']"))
    classifications = extract_text(browse_run("get", "text", "[data-automation='job-detail-classifications']"))
    return {
        "jid": jid,
        "url": url,
        "jd_text": jd_text,
        "company_full": company,
        "work_type_full": work_type,
        "classifications_full": classifications,
    }


def jd_from_raw(j: dict) -> dict:
    """LinkedIn (or any source) row that already has full text in bullets/jd_text."""
    url = (j.get("url") or "").split("#")[0]
    return {
        "jid": job_id_from_url(url),
        "url": url,
        "jd_text": j.get("jd_text") or " ".join(j.get("bullets") or []),
        "company_full": j.get("company") or "",
        "work_type_full": j.get("work_type") or "",
        "classifications_full": j.get("classification") or "",
    }


def rescore_with_jd(j: dict, jd_text: str, criteria: dict, stack_terms: list[str]) -> dict:
    hay = (j.get("title", "") + " " + " ".join(j.get("bullets") or []) + " " + jd_text).lower()
    must = [k.lower() for k in criteria["target_keywords_in_jd"]["must_have_any"]]
    nice = [k.lower() for k in criteria["target_keywords_in_jd"]["nice_to_have"]]
    hits_must = [k for k in must if k in hay]
    hits_nice = [k for k in nice if k in hay]
    hits_stack = [s for s in stack_terms if s in hay]

    yf = criteria.get("years_filter", {})
    hard_pat = yf.get("jd_hard_regex", r"\b(7\+|8\+|10\+|7\s*to\s*10)\s*years?\b")
    override_pat = yf.get("override_regex", r"founding|first \d+ engineers|first technical|first hire|series a|seed")
    deal_year = bool(re.search(hard_pat, hay)) and not re.search(override_pat, hay)

    lang = criteria.get("language_requirement_regex", r"\b(mandarin|chinese|bahasa|bilingual)\b")
    bilingual_required = bool(re.search(lang, hay))

    fit_summary = []
    if hits_must:
        fit_summary.append(f"must_kw: {', '.join(hits_must)}")
    if hits_stack:
        fit_summary.append(f"stack: {', '.join(hits_stack[:6])}")
    if hits_nice:
        fit_summary.append(f"nice: {', '.join(hits_nice[:5])}")
    if deal_year:
        fit_summary.append("⚠️ over years limit (no override signal)")
    if bilingual_required:
        fit_summary.append("⚠️ extra-language requirement")

    return {
        "jd_hits_must": hits_must,
        "jd_hits_nice": hits_nice,
        "jd_hits_stack": hits_stack,
        "deal_year_strict": deal_year,
        "bilingual_required": bilingual_required,
        "fit_summary": fit_summary,
    }


def write_job_md(j: dict, jd: dict, rescored: dict) -> None:
    jid = jd["jid"]
    path = SHORTLIST / f"job_{jid}.md"
    lines = [
        f"# {j['title']}",
        "",
        f"**Company:** {jd.get('company_full') or j.get('company') or '—'}",
        f"**Location:** {j.get('location') or '—'}" + (f" / {j['work_arrangement']}" if j.get('work_arrangement') else ""),
        f"**Salary:** {j.get('salary') or '—'}",
        f"**Work type:** {jd.get('work_type_full') or j.get('work_type') or '—'}",
        f"**Posted:** {j.get('posted') or '—'}",
        f"**Source:** {j.get('source') or '—'}",
        f"**URL:** {jd['url']}",
        "",
        f"**Score:** {j['score']} | breakdown: {j['breakdown']}",
        "",
        "## Fit",
        "",
    ]
    for line in rescored["fit_summary"]:
        lines.append(f"- {line}")
    lines += ["", "## Bullets (from card)", ""]
    for b in j.get("bullets") or []:
        lines.append(f"- {b}")
    lines += ["", "## Full JD", "", "```", jd["jd_text"] or "(no JD text captured)", "```"]
    path.write_text("\n".join(lines))


def main(top_n: int = 30) -> int:
    criteria = load_criteria()
    stack_terms = stack_keywords(criteria)
    scored = json.load(open(SCORED))
    kept = [j for j in scored if not j["rejects"]]
    kept.sort(key=lambda x: x["score"], reverse=True)
    targets = kept[:top_n]
    print(f"fetching JDs for top {len(targets)}", flush=True)

    jds: list[dict] = []
    for j in targets:
        try:
            if j.get("source") == "jobstreet" and "/job/" in (j.get("url") or ""):
                jd = fetch_one_jobstreet(j)
            else:
                jd = jd_from_raw(j)
        except Exception as e:
            print(f"  fail: {e}", flush=True)
            continue
        rescored = rescore_with_jd(j, jd["jd_text"], criteria, stack_terms)
        write_job_md(j, jd, rescored)
        jds.append({"meta": j, "jd": jd, "rescored": rescored})
    JD_DUMP.write_text(json.dumps(jds, indent=2, ensure_ascii=False))
    print(f"\nwrote {len(jds)} JDs -> {JD_DUMP} + {SHORTLIST}/job_<id>.md")
    return 0


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    sys.exit(main(n))
