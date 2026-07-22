"""Skill-demand aggregation, job-archetype clustering, salary-coverage check.

Salary modeling is explicitly NOT attempted here: real coverage in this
corpus is ~3.6% (33/927 jobs), all from one source (Remotive) and none from
Arbeitnow (whose public API doesn't expose salary at all). That's too
sparse and too source-confounded for an honest model -- the coverage
number itself is the finding, reported as such rather than forcing a
regression on 33 points. See tests/test_analysis.py for the sparsity check
that would fail loudly if a future re-fetch showed better coverage.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.preprocessing import MultiLabelBinarizer

MIN_SALARY_COVERAGE_PCT = 15.0  # below this, skip modeling entirely


@dataclass
class SalaryCoverage:
    n_total: int
    n_with_salary: int

    @property
    def pct(self) -> float:
        return 100.0 * self.n_with_salary / self.n_total if self.n_total else 0.0

    @property
    def sufficient_for_modeling(self) -> bool:
        return self.pct >= MIN_SALARY_COVERAGE_PCT


def check_salary_coverage(jobs: list[dict]) -> SalaryCoverage:
    n_with_salary = sum(1 for j in jobs if (j.get("salary_raw") or "").strip())
    return SalaryCoverage(n_total=len(jobs), n_with_salary=n_with_salary)


@dataclass
class ClusterResult:
    job_ids: list[int]
    labels: np.ndarray            # cluster assignment per job
    coords_2d: np.ndarray          # PCA-projected (n_jobs, 2) for plotting
    cluster_top_skills: dict[int, list[str]]  # cluster -> its most distinctive skills


def cluster_jobs(job_skill_map: dict[int, list[str]], n_clusters: int = 5, seed: int = 0) -> ClusterResult | None:
    """KMeans over a binary skill-presence matrix. Only includes jobs that
    have at least one tracked skill (an all-zero row carries no signal and
    would just get assigned arbitrarily). Returns None if there's too
    little data to cluster meaningfully (fewer rows than clusters)."""
    job_ids = [jid for jid, skills in job_skill_map.items() if skills]
    if len(job_ids) < n_clusters * 2:
        return None

    all_skill_names = sorted({s for skills in job_skill_map.values() for s in skills})
    mlb = MultiLabelBinarizer(classes=all_skill_names)
    X = mlb.fit_transform([job_skill_map[jid] for jid in job_ids])

    km = KMeans(n_clusters=n_clusters, random_state=seed, n_init=10)
    labels = km.fit_predict(X)

    # PCA needs n_components <= min(n_samples, n_features); with very low
    # skill diversity (e.g. a tiny corpus dominated by one skill) that can
    # be less than 2. Fall back to 1D (padded with a zero column) rather
    # than crash -- a real edge case, not just defensive paranoia (hit by
    # tests/test_analysis.py::test_cluster_jobs_excludes_jobs_with_no_tracked_skills).
    max_components = min(2, X.shape[0], X.shape[1])
    if max_components < 2:
        coords_1d = PCA(n_components=max_components, random_state=seed).fit_transform(X.astype(float))
        coords = np.hstack([coords_1d, np.zeros((len(job_ids), 1))])
    else:
        coords = PCA(n_components=2, random_state=seed).fit_transform(X.astype(float))

    cluster_top_skills = {}
    for c in range(n_clusters):
        mask = labels == c
        if mask.sum() == 0:
            cluster_top_skills[c] = []
            continue
        skill_freq = X[mask].sum(axis=0)
        top_idx = np.argsort(-skill_freq)[:5]
        cluster_top_skills[c] = [all_skill_names[i] for i in top_idx if skill_freq[i] > 0]

    return ClusterResult(
        job_ids=job_ids, labels=labels, coords_2d=coords, cluster_top_skills=cluster_top_skills,
    )


def niche_probe(jobs: list[dict], phrases: list[str]) -> dict[str, int]:
    """How many postings mention each of a list of niche phrases (e.g.
    'materials informatics') anywhere in title+description. Client-side
    scan since neither source's search param reliably filters server-side."""
    counts = {p: 0 for p in phrases}
    for j in jobs:
        text = f"{j.get('title', '')} {j.get('description', '')}".lower()
        for p in phrases:
            if p.lower() in text:
                counts[p] += 1
    return counts
