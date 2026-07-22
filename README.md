# Job Market Skill-Demand Tracker

Real job postings from two free, keyless public APIs, stored in SQLite,
skill-tagged, clustered into archetypes. Not materials-science-adjacent —
built to develop general data-pipeline + sklearn skills, and doubles as
literal market intelligence for my own Materials Informatics / Applied AI
job search.

![Python](https://img.shields.io/badge/python-3.11+-blue) ![Streamlit](https://img.shields.io/badge/streamlit-1.38+-red) ![scikit--learn](https://img.shields.io/badge/scikit--learn-1.4+-orange)

## Why this exists

"What skills does the market actually want, and does my target job title
even exist yet?" is a real question for a PhD-to-AI career transition, and
it's a genuine end-to-end data pipeline: fetch → clean → store → extract →
cluster → report. Exercises exactly what's next on the study roadmap
(sklearn pipelines, clustering, SQL) on a dataset that has nothing to do
with radiative cooling.

## Data

**Remotive** (remote tech jobs, keyless) + **Arbeitnow** (EU job board,
keyless, paginated). Both free, no signup. 927 real postings fetched
2026-07-22, bundled as `sample_data/jobs.db` — not re-fetched on every
dashboard view, out of respect for both APIs' rate-limit guidance
(Remotive explicitly asks for ≤4 requests/day).

**Verified, not assumed:** Remotive's `search`/`category` query params do
not actually filter server-side — a query for "data scientist" returns the
identical 41-job list as no query at all. Confirmed by direct comparison,
documented rather than silently worked around. All keyword filtering here
happens client-side after fetching the full (small) Remotive set and the
full (larger, paginated) Arbeitnow set.

## Pipeline

- `fetch.py` — Remotive + Arbeitnow clients, retry/backoff, daily disk cache
- `db.py` — raw SQLite (`jobs`, `job_skills` tables + `v_skill_demand` view)
- `skills.py` — curated skill taxonomy, word-boundary regex extraction
- `ingest.py` — fetch → normalize → store → tag, idempotent (safe to re-run)
- `analysis.py` — skill-demand aggregation, KMeans clustering + PCA, salary-coverage gate, niche-title probe
- `app.py` — Streamlit UI: 4 tabs

## A real bug this project caught (and fixed) — not a hypothetical

Initial skill-demand results ranked **"Go" as the #1 skill (124 postings)**.
Inspecting the actual matched text showed it was almost entirely the common
verb "go" ("go through", "go out") — word-boundary regex can't distinguish
the Go language from ordinary English. **"R" was worse**: it matched the
German gender-neutral suffix `(r)` (as in `Auszubildende(r)`) across this
corpus's many German-language Arbeitnow postings. Both were verified via
direct text inspection, then removed from the taxonomy with the reasoning
left in a comment — not silently dropped, not hidden.

## Honesty checkpoints (same discipline as the rest of this portfolio)

- **Salary coverage: 33/927 = 3.6%.** Below this project's 15% threshold
  for trusting a model — Arbeitnow's public API has no salary field at
  all, and Remotive's is inconsistent. **No salary prediction is shown.**
  The coverage number is the finding, reported as such in the app's
  "Data & Honesty" tab, not hidden behind a model that looks precise on 33
  confounded data points.
- **Niche-title probe**: "materials informatics" and "materials science"
  both return **zero hits** across all 927 postings — a real signal about
  how (or whether) the target title exists in the general job market yet,
  not a bug.

## Run it

```bash
pip install -r requirements.txt
python ingest.py     # rebuilds sample_data/jobs.db from live APIs (cached daily)
pytest tests/        # 22 tests: extraction correctness, DB idempotency, clustering edge cases
streamlit run app.py
```

## Project structure

```
job_market_tracker/
├── fetch.py                  # Remotive + Arbeitnow API clients
├── db.py                     # SQLite schema + queries
├── skills.py                 # skill taxonomy + regex extraction
├── ingest.py                 # fetch -> store -> tag orchestration
├── analysis.py                # clustering, salary-coverage gate, niche probe
├── app.py                     # Streamlit UI
├── tests/                     # 22 offline tests
└── sample_data/jobs.db        # bundled snapshot (927 real postings, 2026-07-22)
```
