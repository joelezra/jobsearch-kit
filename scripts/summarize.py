"""Generate the final ranked shortlist from jds.json.

Output: shortlist/SUMMARY.md — the human-facing pick list, tiered.
"""
from __future__ import annotations

import json

from _common import ROOT

JDS = ROOT / "shortlist" / "jds.json"
OUT = ROOT / "shortlist" / "SUMMARY.md"


def rank_tier(j: dict) -> str:
    r = j["rescored"]
    m = j["meta"]
    if r["deal_year_strict"] and not r["bilingual_required"]:
        return "B-soft"
    if r["bilingual_required"]:
        return "B-lang"
    if m["score"] >= 55 and len(r["jd_hits_must"]) >= 1 and len(r["jd_hits_stack"]) >= 3:
        return "A"
    if m["score"] >= 50 and len(r["jd_hits_must"]) >= 1:
        return "A-"
    return "B"


def main() -> int:
    data = json.load(open(JDS))
    for j in data:
        j["tier"] = rank_tier(j)

    tiers: dict[str, list[dict]] = {"A": [], "A-": [], "B": [], "B-soft": [], "B-lang": []}
    for j in data:
        tiers[j["tier"]].append(j)
    for t in tiers:
        tiers[t].sort(key=lambda x: x["meta"]["score"], reverse=True)

    lines = [
        "# Final shortlist",
        "",
        f"{len(data)} top-scored JDs fetched and tiered.",
        "",
        "## Legend",
        "- **A** = high-fit, apply first (score ≥55 + must-keyword + ≥3 stack hits)",
        "- **A-** = solid fit, apply (score ≥50 + ≥1 must-keyword)",
        "- **B** = worth review, lower JD-keyword fit",
        "- **B-soft** = over the years limit, no founding/small-team override — apply only if you want to",
        "- **B-lang** = an extra-language requirement (e.g. Mandarin) you may not meet",
        "",
    ]

    def table(rows: list[dict], title: str) -> None:
        if not rows:
            return
        lines.append(f"## {title} ({len(rows)})")
        lines.append("")
        lines.append("| # | Score | Title | Company | Salary | Loc / Mode | Must-kw / Stack | Src | File |")
        lines.append("|---|------:|-------|---------|--------|------------|------------------|-----|------|")
        for i, j in enumerate(rows, 1):
            m, jd, r = j["meta"], j["jd"], j["rescored"]
            sal = m.get("salary") or "—"
            loc = m.get("location") or "—"
            if m.get("work_arrangement"):
                loc += f" / {m['work_arrangement']}"
            must = ",".join(r["jd_hits_must"][:4]) or "—"
            stack = ",".join(r["jd_hits_stack"][:6]) or "—"
            title = (m["title"] or "?").replace("|", "/")[:55]
            company = (jd.get("company_full") or m.get("company") or "?").replace("|", "/")[:30]
            src = m.get("source") or "—"
            lines.append(
                f"| {i} | {m['score']} | [{title}]({jd['url']}) | {company} | {sal} | {loc} | {must} / {stack} | {src} | [job_{jd['jid']}.md](job_{jd['jid']}.md) |"
            )
        lines.append("")

    table(tiers["A"], "Tier A — apply first")
    table(tiers["A-"], "Tier A− — strong fits, apply")
    table(tiers["B"], "Tier B — worth review")
    table(tiers["B-soft"], "Tier B-soft — over years limit (no override)")
    table(tiers["B-lang"], "Tier B-lang — extra-language requirement")

    lines += [
        "## How to use",
        "",
        "1. Read each Tier A / A- JD via the file column.",
        "2. Pick which to apply to. Tell the agent the job IDs (e.g. `apply 92011932, 91943405`).",
        "3. It generates `applications/<slug>/cover_letter.md` (+ optional tailored CV) from `master_cv.yaml`.",
        "4. You review and submit yourself. No auto-apply.",
        "",
    ]

    OUT.write_text("\n".join(lines))
    print(f"wrote {OUT}")
    print("\n".join(lines[:50]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
