"""SQLite schema for the job-market corpus. Raw parameterized SQL, no ORM."""
from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    external_id TEXT NOT NULL,
    title TEXT NOT NULL,
    company TEXT,
    location TEXT,
    remote INTEGER NOT NULL DEFAULT 0,
    salary_raw TEXT,
    url TEXT,
    posted_at TEXT,
    fetched_at TEXT NOT NULL,
    description TEXT,
    UNIQUE(source, external_id)
);

CREATE TABLE IF NOT EXISTS job_skills (
    job_id INTEGER NOT NULL REFERENCES jobs(id),
    skill TEXT NOT NULL,
    PRIMARY KEY (job_id, skill)
);

CREATE VIEW IF NOT EXISTS v_skill_demand AS
SELECT skill, COUNT(*) AS n_postings
FROM job_skills
GROUP BY skill
ORDER BY n_postings DESC;
"""


def connect(path: str | Path = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def upsert_job(conn: sqlite3.Connection, job: dict) -> int | None:
    """Insert a job if (source, external_id) is new. Returns the row id, or
    None if it already existed (kept idempotent -- re-running ingest is safe)."""
    cur = conn.execute(
        "SELECT id FROM jobs WHERE source = ? AND external_id = ?",
        (job["source"], job["external_id"]),
    )
    existing = cur.fetchone()
    if existing:
        return None

    cur = conn.execute(
        "INSERT INTO jobs (source, external_id, title, company, location, remote, "
        "salary_raw, url, posted_at, fetched_at, description) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (job["source"], job["external_id"], job["title"], job.get("company"),
         job.get("location"), int(job.get("remote", False)), job.get("salary_raw"),
         job.get("url"), job.get("posted_at"), job["fetched_at"], job.get("description", "")),
    )
    conn.commit()
    return cur.lastrowid


def set_job_skills(conn: sqlite3.Connection, job_id: int, skills: list[str]) -> None:
    conn.execute("DELETE FROM job_skills WHERE job_id = ?", (job_id,))
    conn.executemany(
        "INSERT OR IGNORE INTO job_skills (job_id, skill) VALUES (?, ?)",
        [(job_id, s) for s in skills],
    )
    conn.commit()


def all_jobs(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute("SELECT * FROM jobs").fetchall()
    return [dict(r) for r in rows]


def skill_demand(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute("SELECT * FROM v_skill_demand").fetchall()
    return [dict(r) for r in rows]


def job_skill_matrix(conn: sqlite3.Connection) -> dict[int, list[str]]:
    """job_id -> list of skills, for building a skill-presence feature matrix."""
    rows = conn.execute("SELECT job_id, skill FROM job_skills").fetchall()
    out: dict[int, list[str]] = {}
    for r in rows:
        out.setdefault(r["job_id"], []).append(r["skill"])
    return out
