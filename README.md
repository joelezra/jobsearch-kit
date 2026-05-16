# Job-Search Kit

A personal, agent-driven job hunt: it **interviews you**, builds a master CV
and search criteria from your answers, scrapes **JobStreet** + **LinkedIn**,
scores every listing against what you actually want, surfaces a tiered
shortlist, then drafts tailored cover letters for the ones you greenlight.

No auto-apply. No credential handling. You stay in the loop and submit
yourself.

## How it works

```
interview you  →  master_cv.yaml + criteria.yaml
       │
       ▼
JobStreet search ─┐
LinkedIn search ──┤→  shortlist/raw.json  →  score.py  →  fetch_jds.py  →  summarize.py
                  │                                                          │
                  └──────────────────────────────────────────────────────────┘
                                                                              ▼
                                                          shortlist/SUMMARY.md (Tier A/A-/B…)
                                                                              │
                                                          you pick  →  applications/<co>/cover_letter.md
```

The agent (Claude Code) drives the whole thing — see `CLAUDE.md`. You can also
run the scripts by hand.

## Quick start

```bash
git clone https://github.com/joelezra/jobsearch-kit.git
cd jobsearch-kit

# isolated env (recommended)
python3 -m venv .venv
source .venv/bin/activate                # Windows: .venv\Scripts\activate
pip install -r requirements.txt          # or: bash setup.sh

# 1. Open in Claude Code and say: "interview me and start my job search."
#    It runs interview/interview-guide.md, then writes the two configs.
#
#    Or do it manually:
cp criteria.example.yaml  criteria.yaml   # edit
cp master_cv.example.yaml master_cv.yaml  # edit (the agent fills this best)
```

### JobStreet source (uses your logged-in Chrome)

Needs the Browserbase `browse` CLI. Install the plugin in Claude Code:
`/plugin marketplace add browserbase/skills` → `/plugin install browse@browserbase`,
restart. Point it at your local Chrome and log into JobStreet there:

```bash
browse env local --auto-connect
python scripts/search_jobstreet.py
```

### LinkedIn source (optional, no login)

Public guest API. Residential IP recommended (see `scripts/linkedin/README.md`):

```bash
python scripts/linkedin/linkedin_jobs.py \
  --keywords "AI agent engineer" --location "Singapore" \
  --tpr r2592000 --max-pages 4 --out li_agent.json
python scripts/linkedin/to_raw.py li_agent.json     # → shortlist/raw.json
```

### Score → shortlist (same for both sources)

```bash
python scripts/score.py          # → shortlist/scored.json, shortlist/TOP.md
python scripts/fetch_jds.py 30   # → shortlist/job_<id>.md, shortlist/jds.json
python scripts/summarize.py      # → shortlist/SUMMARY.md   ← read this
```

Pick from `SUMMARY.md`, tell the agent the job IDs, and it drafts
`applications/<company>/cover_letter.md` from your `master_cv.yaml`.

## Layout

```
jobsearch-kit/
  README.md                  this file
  CLAUDE.md                  agent playbook (the loop, guardrails)
  requirements.txt  setup.sh
  criteria.example.yaml      → copy to criteria.yaml  (search + scoring)
  master_cv.example.yaml     → copy to master_cv.yaml (tailoring ground truth)
  interview/interview-guide.md   the self-interview question bank
  scripts/
    search_jobstreet.py  parse_jobstreet.py   JobStreet source
    score.py  fetch_jds.py  summarize.py       shared pipeline (source-agnostic)
    _common.py                                 config/root helpers
    linkedin/
      linkedin_jobs.py  filter_jobs.py         LinkedIn source
      to_raw.py                                adapter → shared pipeline
      README.md  test_linkedin_jobs.py
  shortlist/                 generated output (git-ignored)
  applications/              tailored cover letters / CVs (git-ignored)
  examples/
    job_SAMPLE.md            what a scored JD looks like
    interview-prep-template/  copy per booked interview
```

## Privacy

`criteria.yaml`, `master_cv.yaml`, `shortlist/`, `applications/` are
git-ignored — they hold your real CV, picks, and cover letters. Only the
templates and scripts are meant to be shared. Don't commit your filled
configs to a public repo.

## Notes
- LinkedIn scraping uses public, no-login data — fine for personal use; don't
  repackage listings into a product without reading the ToS.
- Scoring is a *filter to spend attention well*, not a verdict. The agent is
  told to add judgment on top, not just hand you the table.
