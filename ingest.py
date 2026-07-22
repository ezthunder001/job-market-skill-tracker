"""Fetch both sources, normalize into a common shape, store, extract skills.

Run standalone: `python ingest.py` builds/updates sample_data/jobs.db.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from fetch import fetch_remotive, fetch_arbeitnow
from db import connect, upsert_job, set_job_skills
from skills import extract_skills

DB_PATH = Path(__file__).parent / "sample_data" / "jobs.db"

_TAG_RE = re.compile(r"<[^>]+>")


def _strip_html(text: str) -> str:
    return _TAG_RE.sub(" ", text or "")


def _normalize_remotive(j: dict) -> dict:
    return {
        "source": "remotive",
        "external_id": str(j["id"]),
        "title": j.get("title", ""),
        "company": j.get("company_name"),
        "location": j.get("candidate_required_location"),
        "remote": True,  # Remotive is remote-only by definition
        "salary_raw": j.get("salary") or None,
        "url": j.get("url"),
        "posted_at": j.get("publication_date"),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "description": _strip_html(j.get("description", "")),
    }


def _normalize_arbeitnow(j: dict) -> dict:
    return {
        "source": "arbeitnow",
        "external_id": j.get("slug", str(j.get("job_id", ""))),
        "title": j.get("title", ""),
        "company": j.get("company_name"),
        "location": j.get("location"),
        "remote": bool(j.get("remote", False)),
        "salary_raw": None,  # Arbeitnow's public API doesn't expose salary
        "url": j.get("url"),
        "posted_at": (
            datetime.fromtimestamp(j["created_at"], tz=timezone.utc).isoformat()
            if j.get("created_at") else None
        ),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "description": _strip_html(j.get("description", "")),
    }


def run(db_path: Path = DB_PATH) -> dict:
    conn = connect(db_path)

    remotive_raw = fetch_remotive()
    arbeitnow_raw = fetch_arbeitnow()

    n_inserted = 0
    n_with_skills = 0
    for raw, normalize in ((remotive_raw, _normalize_remotive), (arbeitnow_raw, _normalize_arbeitnow)):
        for j in raw:
            job = normalize(j)
            job_id = upsert_job(conn, job)
            if job_id is None:
                continue
            n_inserted += 1
            skills = extract_skills(f"{job['title']} {job['description']}")
            if skills:
                set_job_skills(conn, job_id, skills)
                n_with_skills += 1

    return {
        "remotive_fetched": len(remotive_raw),
        "arbeitnow_fetched": len(arbeitnow_raw),
        "jobs_inserted": n_inserted,
        "jobs_with_tracked_skills": n_with_skills,
    }


if __name__ == "__main__":
    import json
    stats = run()
    print(json.dumps(stats, indent=2))
