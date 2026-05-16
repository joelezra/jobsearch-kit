# LinkedIn source

Two-stage scraper for LinkedIn's **public guest jobs API**. No login required,
but a residential IP is strongly recommended — cloud/VPN IPs get 403'd.

## Files
- `linkedin_jobs.py` — scraper CLI (search + per-job detail enrichment → JSON/CSV)
- `filter_jobs.py` — quick regex + salary-floor slice of a `jobs.json`
- `to_raw.py` — **adapter**: maps `jobs.json` onto `shortlist/raw.json` so the
  shared `score.py` / `fetch_jds.py` / `summarize.py` pipeline can rank it
- `test_linkedin_jobs.py` — parser unit tests

## Flow into the shared pipeline

```bash
# 1. Scrape (run a few keyword variants, last 30 days)
python scripts/linkedin/linkedin_jobs.py \
  --keywords "AI agent engineer" --location "Singapore" \
  --tpr r2592000 --max-pages 4 --out li_agent.json

python scripts/linkedin/linkedin_jobs.py \
  --keywords "LLM engineer" --location "Malaysia" \
  --tpr r2592000 --max-pages 4 --out li_llm.json

# 2. Fold into the shared raw.json (dedupes by id; appends by default)
python scripts/linkedin/to_raw.py li_agent.json li_llm.json

# 3. Same pipeline as JobStreet from here
python scripts/score.py
python scripts/fetch_jds.py 30      # LinkedIn rows already have full JD text
python scripts/summarize.py
```

You can mix sources: run `search_jobstreet.py` first, then
`to_raw.py li_*.json` (append mode) before `score.py`, and the final
`SUMMARY.md` will tier JobStreet + LinkedIn together (the `Src` column shows
which is which).

## Filters

| Flag | Param | Values |
|---|---|---|
| `--tpr` | `f_TPR` | `r86400` 24h · `r604800` 7d · `r2592000` 30d |
| `--experience` | `f_E` | `1` intern · `2` entry · `3` assoc · `4` mid-senior · `5` director |
| `--job-type` | `f_JT` | `F` full-time · `P` part-time · `C` contract · `I` internship |
| `--workplace` | `f_WT` | `1` on-site · `2` remote · `3` hybrid |

## If you get 403s

Use a `{url}`-templated proxy (ScraperAPI has a free tier):

```bash
export SCRAPER_PROXY='https://api.scraperapi.com?api_key=YOUR_KEY&url={url}'
python scripts/linkedin/linkedin_jobs.py --keywords "..." --location "..."
```

Raw HTTP(S) proxies: `export HTTPS_PROXY=http://user:pass@host:port`.

## Gotchas
- Salary is rarely posted on LinkedIn — `to_raw.py` keeps salary-less rows;
  scoring gives them partial `comp_fit` and marks them `comp:undisclosed`.
- ~1000-result cap per query. Slice by keyword × experience × workplace, then
  `to_raw.py` dedupes by id.
- Class names drift. If a working IP suddenly returns 0 jobs, LinkedIn changed
  markup — update the regex matchers in `_parse_search` / `_parse_detail`.
- Public data, no login, no personal data — fine for personal use. Don't
  repackage listings into a product without checking the ToS.
