"""Public, keyless job-board API clients: Remotive + Arbeitnow.

Both APIs are free and require no key. Politeness matters -- Remotive's own
docs ask for at most ~4 requests/day and Arbeitnow's ask not to "abuse" the
endpoint -- so every response is cached to disk with a timestamp and never
re-fetched within the same day.

Note on Remotive: as of this writing its public `search`/`category` query
params are not actually filtering server-side (verified: identical 41-job
response regardless of query) -- likely a free-tier degradation. Filtering
is therefore done client-side in ingest.py, and Remotive is treated as a
small supplementary source, not the primary corpus (that's Arbeitnow, which
does support real pagination).
"""
from __future__ import annotations

import json
import time
from datetime import date
from pathlib import Path

import requests

CACHE_DIR = Path(__file__).parent / "cache"
REMOTIVE_URL = "https://remotive.com/api/remote-jobs"
ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"


class FetchError(Exception):
    """Raised when a job-board API fails after retries. Never silently
    swallowed into an empty list -- an API outage is not the same fact as
    'there are no jobs today'."""


def _cached_get(url: str, params: dict, cache_key: str, max_retries: int = 3) -> dict:
    CACHE_DIR.mkdir(exist_ok=True)
    cpath = CACHE_DIR / f"{cache_key}_{date.today().isoformat()}.json"
    if cpath.exists():
        return json.loads(cpath.read_text(encoding="utf-8"))

    delay = 2.0
    last_err = "unknown"
    for attempt in range(max_retries):
        resp = requests.get(url, params=params, timeout=20)
        if resp.status_code == 200:
            data = resp.json()
            cpath.write_text(json.dumps(data), encoding="utf-8")
            return data
        if resp.status_code == 429:
            last_err = f"429 rate-limited (attempt {attempt + 1}/{max_retries})"
            time.sleep(delay)
            delay *= 2
            continue
        last_err = f"HTTP {resp.status_code}: {resp.text[:200]}"
        break

    raise FetchError(f"{cache_key} fetch failed: {last_err}")


def fetch_remotive() -> list[dict]:
    """Remotive's full current listing (server-side filtering isn't
    reliable -- see module docstring). ~40 jobs typically."""
    data = _cached_get(REMOTIVE_URL, {}, cache_key="remotive")
    return data.get("jobs", [])


def fetch_arbeitnow(max_pages: int = 9) -> list[dict]:
    """Arbeitnow's full paginated listing, ~100 jobs/page. Stops early if a
    page comes back empty (observed cutoff around page 9-10)."""
    all_jobs = []
    for page in range(1, max_pages + 1):
        data = _cached_get(ARBEITNOW_URL, {"page": page}, cache_key=f"arbeitnow_p{page}")
        jobs = data.get("data", [])
        if not jobs:
            break
        all_jobs.extend(jobs)
    return all_jobs
