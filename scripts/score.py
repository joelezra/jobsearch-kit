"""Score shortlist/raw.json listings against criteria.yaml.

Output: shortlist/scored.json + shortlist/TOP.md (top-N table).
Source-agnostic: works on JobStreet listings and on LinkedIn listings
that were converted via scripts/linkedin/to_raw.py.
"""
from __future__ import annotations

import json
import re
import sys

from _common import ROOT, load_criteria, stack_keywords

RAW = ROOT / "shortlist" / "raw.json"
SCORED = ROOT / "shortlist" / "scored.json"
TOP_MD = ROOT / "shortlist" / "TOP.md"


def parse_salary(s: str | None) -> tuple[int | None, int | None]:
    if not s:
        return None, None
    nums = [int(x.replace(",", "")) for x in re.findall(r"(?:RM|S?\$|SGD|USD)\s*([\d,]+)", s)]
    if not nums:
        nums = [int(x.replace(",", "")) for x in re.findall(r"\b([\d,]{4,})\b", s)]
    if not nums:
        return None, None
    if len(nums) == 1:
        return nums[0], nums[0]
    return min(nums), max(nums)


def is_per_month(s: str | None) -> bool:
    return bool(s and "per month" in s.lower())


def text_haystack(j: dict) -> str:
    bits = [
        j.get("title") or "",
        " ".join(j.get("bullets") or []),
        j.get("sub_classification") or "",
        j.get("classification") or "",
        j.get("company") or "",
    ]
    return " ".join(bits).lower()


def score_listing(j: dict, criteria: dict, stack_terms: list[str]) -> dict:
    rubric = criteria["scoring_rubric"]
    hay = text_haystack(j)
    title_l = (j.get("title") or "").lower()
    breakdown: dict[str, float] = {}
    reasons: list[str] = []
    rejects: list[str] = []

    # ---- HARD FILTERS ----
    junior_kw = criteria.get("seniority", {}).get("reject_title_keywords",
                ["intern", "internship", "fresh grad", "fresh graduate", "trainee"])
    if any(k in title_l for k in junior_kw):
        rejects.append("title=junior/intern")

    yf = criteria.get("years_filter", {})
    hard_pat = yf.get("hard_regex", r"\b(7\+|7 to|8\+|10\+)\s*years?\b")
    override_pat = yf.get("override_regex", r"founding|first \d+ engineers|small team|series a|seed stage")
    if re.search(hard_pat, hay) or "principal" in title_l or "staff" in title_l:
        if not re.search(override_pat, hay):
            rejects.append("seniority=staff/principal/over-limit-years")

    deal = criteria.get("deal_breakers") or []
    dl_kw = []
    for d in deal:
        dl = d.lower()
        if "mlm" in dl or "pyramid" in dl:
            dl_kw += ["mlm", "multi-level marketing", "direct selling", "pyramid"]
        if "casino" in dl or "gambling" in dl:
            dl_kw += ["casino", "online gambling", "betting"]
    for k in dl_kw:
        if k in hay:
            rejects.append(f"deal_breaker={k}")
            break

    smin, smax = parse_salary(j.get("salary"))
    comp = criteria.get("compensation", {})
    floor = comp.get("min_monthly", 0)
    if floor and is_per_month(j.get("salary")) and smax is not None and smax < floor:
        rejects.append(f"salary_max={smax}<floor={floor}")

    # ---- SOFT SCORING ----
    targets = [t.lower() for t in criteria.get("target_titles", [])]
    partial_pat = criteria.get("title_partial_regex", r"\b(ai|llm|agent|ml|machine learning|nlp|automation|engineer|developer)\b")
    tf = 0
    for t in targets:
        if t in title_l:
            tf = rubric["title_fit"]
            reasons.append(f"title_fit:'{t}'")
            break
    if tf == 0 and re.search(partial_pat, title_l):
        tf = rubric["title_fit"] * 0.6
        reasons.append("title_fit:partial")
    breakdown["title_fit"] = tf

    must = [k.lower() for k in criteria.get("target_keywords_in_jd", {}).get("must_have_any", [])]
    nice = [k.lower() for k in criteria.get("target_keywords_in_jd", {}).get("nice_to_have", [])]
    hits_must = [k for k in must if k in hay]
    hits_nice = [k for k in nice if k in hay]
    kw_score = 0
    if hits_must:
        kw_score += rubric["jd_keyword_hit"] * 0.6
        reasons.append(f"must_kw:{','.join(hits_must[:3])}")
    if hits_nice:
        kw_score += min(rubric["jd_keyword_hit"] * 0.4, len(hits_nice) * 2)
        reasons.append(f"nice_kw:{','.join(hits_nice[:3])}")
    breakdown["jd_keyword_hit"] = kw_score

    stack_hits = [s for s in stack_terms if s in hay]
    so = min(rubric["stack_overlap"], len(stack_hits) * 3)
    breakdown["stack_overlap"] = so
    if stack_hits:
        reasons.append(f"stack:{','.join(stack_hits[:4])}")

    cf = 0
    if is_per_month(j.get("salary")) and smin is not None and smax is not None:
        target = comp.get("target_monthly", 0)
        stretch = comp.get("stretch_monthly", 0)
        if stretch and smax >= stretch:
            cf = rubric["comp_fit"]
            reasons.append(f"comp:stretch+({smax})")
        elif target and smax >= target:
            cf = rubric["comp_fit"] * 0.85
            reasons.append(f"comp:target+({smax})")
        elif floor and smax >= floor:
            cf = rubric["comp_fit"] * 0.5
            reasons.append(f"comp:above-floor({smax})")
        else:
            cf = rubric["comp_fit"] * 0.5
    else:
        cf = rubric["comp_fit"] * 0.4
        reasons.append("comp:undisclosed")
    breakdown["comp_fit"] = cf

    cq = 0
    if "Strong applicant" in (j.get("applicant_signals") or []):
        cq += 4
        reasons.append("signal:strong-applicant")
    if j.get("bullets") and len(j["bullets"]) >= 3:
        cq += 3
    if j.get("company") and len(j["company"]) > 4:
        cq += 1
    if j.get("work_arrangement") in {"Hybrid", "Remote"}:
        cq += 2
    breakdown["company_quality"] = min(rubric["company_quality"], cq)

    loc = (j.get("location") or "").lower()
    geo = [g.lower() for g in criteria.get("location", {}).get("preferred_geo", [])]
    lf = 0
    if geo and any(k in loc for k in geo):
        lf = rubric["location_fit"]
    elif j.get("work_arrangement") == "Remote":
        lf = rubric["location_fit"]
    elif not geo:
        lf = rubric["location_fit"] * 0.5
    breakdown["location_fit"] = lf

    total = sum(breakdown.values())
    return {
        "score": round(total, 1),
        "breakdown": {k: round(v, 1) for k, v in breakdown.items()},
        "reasons": reasons,
        "rejects": rejects,
    }


def main() -> int:
    criteria = load_criteria()
    stack_terms = stack_keywords(criteria)
    if not RAW.exists():
        raise SystemExit(f"{RAW} not found. Run a search first (search_jobstreet.py or linkedin/to_raw.py).")
    raw = json.load(open(RAW))
    print(f"loaded {len(raw)} listings")

    scored = []
    for j in raw:
        s = score_listing(j, criteria, stack_terms)
        scored.append({**j, **s})

    kept = [j for j in scored if not j["rejects"]]
    rejected = [j for j in scored if j["rejects"]]
    kept.sort(key=lambda x: x["score"], reverse=True)
    print(f"kept: {len(kept)}, rejected: {len(rejected)}")

    SCORED.write_text(json.dumps(scored, indent=2, ensure_ascii=False))

    lines = ["# Top scored listings", "",
             f"Source: `shortlist/raw.json` ({len(raw)} unique). Filtered by `criteria.yaml`.", "",
             f"**Kept:** {len(kept)} | **Rejected:** {len(rejected)}\n",
             "| # | Score | Title | Company | Salary | Loc / Mode | Reasons |",
             "|---|------:|-------|---------|--------|------------|---------|"]
    for i, j in enumerate(kept[:40], 1):
        sal = j.get("salary") or "—"
        loc = j.get("location") or "—"
        if j.get("work_arrangement"):
            loc += f" / {j['work_arrangement']}"
        reasons = "; ".join(j["reasons"][:3])
        title = (j["title"] or "?").replace("|", "/")[:60]
        company = (j.get("company") or "?").replace("|", "/")[:30]
        lines.append(f"| {i} | {j['score']} | [{title}]({j.get('url') or ''}) | {company} | {sal} | {loc} | {reasons} |")
    lines.append("\n## Rejections (sample)\n")
    for j in rejected[:20]:
        lines.append(f"- ~~{(j['title'] or '?')[:60]}~~ — {', '.join(j['rejects'])}")
    TOP_MD.write_text("\n".join(lines))
    print(f"wrote {SCORED} and {TOP_MD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
