import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from analysis import check_salary_coverage, cluster_jobs, niche_probe, MIN_SALARY_COVERAGE_PCT


def test_salary_coverage_computes_percent_correctly():
    jobs = [{"salary_raw": "$100k"}, {"salary_raw": None}, {"salary_raw": ""}, {"salary_raw": "$50k"}]
    cov = check_salary_coverage(jobs)
    assert cov.n_total == 4
    assert cov.n_with_salary == 2
    assert cov.pct == 50.0


def test_salary_coverage_flags_real_corpus_sparsity_as_insufficient():
    # This is the actual real-world scenario this project hit: 33/927 = 3.6%.
    jobs = [{"salary_raw": "$100k"}] * 33 + [{"salary_raw": None}] * (927 - 33)
    cov = check_salary_coverage(jobs)
    assert cov.pct < MIN_SALARY_COVERAGE_PCT
    assert not cov.sufficient_for_modeling


def test_salary_coverage_empty_corpus_does_not_divide_by_zero():
    cov = check_salary_coverage([])
    assert cov.pct == 0.0
    assert not cov.sufficient_for_modeling


def test_cluster_jobs_returns_none_when_too_few_jobs():
    job_skill_map = {1: ["Python"], 2: ["SQL"]}  # 2 jobs, default n_clusters=5
    assert cluster_jobs(job_skill_map, n_clusters=5) is None


def test_cluster_jobs_separates_two_distinct_skill_groups():
    # Two clearly separable groups of jobs by skill profile -- a working
    # clustering must put them in different clusters more often than not.
    job_skill_map = {}
    for i in range(10):
        job_skill_map[i] = ["Python", "Machine Learning"]
    for i in range(10, 20):
        job_skill_map[i] = ["React", "TypeScript"]

    result = cluster_jobs(job_skill_map, n_clusters=2)
    assert result is not None
    labels_group_a = set(result.labels[[result.job_ids.index(i) for i in range(10)]])
    labels_group_b = set(result.labels[[result.job_ids.index(i) for i in range(10, 20)]])
    # The two groups should land in (mostly) different clusters.
    assert labels_group_a != labels_group_b


def test_cluster_jobs_excludes_jobs_with_no_tracked_skills():
    job_skill_map = {i: ["Python"] for i in range(10)}
    job_skill_map[99] = []  # no tracked skills -- should be excluded
    result = cluster_jobs(job_skill_map, n_clusters=2)
    assert 99 not in result.job_ids


def test_niche_probe_counts_case_insensitive_substring_matches():
    jobs = [
        {"title": "Materials Informatics Scientist", "description": "Great role"},
        {"title": "Data Scientist", "description": "materials informatics is not required"},
        {"title": "Chef", "description": "cooking role"},
    ]
    counts = niche_probe(jobs, ["materials informatics"])
    assert counts["materials informatics"] == 2


def test_niche_probe_zero_hits_is_a_valid_result_not_an_error():
    jobs = [{"title": "Chef", "description": "cooking role"}]
    counts = niche_probe(jobs, ["materials informatics"])
    assert counts["materials informatics"] == 0
