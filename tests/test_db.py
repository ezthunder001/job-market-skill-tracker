import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from db import connect, upsert_job, set_job_skills, all_jobs, skill_demand, job_skill_matrix


@pytest.fixture
def conn():
    return connect(":memory:")


def _job(external_id="1", title="Data Scientist"):
    return {
        "source": "remotive", "external_id": external_id, "title": title,
        "company": "Acme", "location": "Remote", "remote": True,
        "salary_raw": None, "url": "http://example.com", "posted_at": None,
        "fetched_at": "2026-07-22T00:00:00", "description": "Python and SQL required.",
    }


def test_upsert_job_inserts_new_row(conn):
    job_id = upsert_job(conn, _job())
    assert job_id is not None
    assert len(all_jobs(conn)) == 1


def test_upsert_job_is_idempotent_on_same_source_and_external_id(conn):
    upsert_job(conn, _job())
    second = upsert_job(conn, _job())
    assert second is None  # already exists, not re-inserted
    assert len(all_jobs(conn)) == 1


def test_different_sources_with_same_external_id_are_both_kept(conn):
    upsert_job(conn, _job(external_id="1"))
    job2 = dict(_job(external_id="1"))
    job2["source"] = "arbeitnow"
    upsert_job(conn, job2)
    assert len(all_jobs(conn)) == 2


def test_set_job_skills_and_skill_demand_view(conn):
    job_id = upsert_job(conn, _job())
    set_job_skills(conn, job_id, ["Python", "SQL"])
    demand = {row["skill"]: row["n_postings"] for row in skill_demand(conn)}
    assert demand["Python"] == 1
    assert demand["SQL"] == 1


def test_set_job_skills_replaces_not_appends(conn):
    job_id = upsert_job(conn, _job())
    set_job_skills(conn, job_id, ["Python"])
    set_job_skills(conn, job_id, ["SQL"])  # re-tagging should replace, not add
    matrix = job_skill_matrix(conn)
    assert matrix[job_id] == ["SQL"]


def test_job_skill_matrix_shape(conn):
    j1 = upsert_job(conn, _job(external_id="1"))
    j2 = upsert_job(conn, _job(external_id="2"))
    set_job_skills(conn, j1, ["Python"])
    set_job_skills(conn, j2, ["SQL", "Docker"])
    matrix = job_skill_matrix(conn)
    assert set(matrix[j1]) == {"Python"}
    assert set(matrix[j2]) == {"SQL", "Docker"}
