"""Job Market Skill-Demand Tracker — Streamlit front-end.

Real job postings from two free, keyless public APIs (Remotive + Arbeitnow),
stored in SQLite, skill-tagged by regex, clustered into job archetypes.
Salary modeling is skipped and reported as a coverage finding instead of
being forced on a too-sparse sample -- see the Data & Honesty section below.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import streamlit as st

from db import connect, all_jobs, skill_demand, job_skill_matrix
from analysis import check_salary_coverage, cluster_jobs, niche_probe
from skills import skill_category

st.set_page_config(page_title="Job Market Skill-Demand Tracker", page_icon="📊", layout="wide")

DB_PATH = Path(__file__).parent / "sample_data" / "jobs.db"

st.title("📊 Job Market Skill-Demand Tracker")
st.caption(
    "Real job postings from two free, keyless APIs (Remotive + Arbeitnow), "
    "skill-tagged and clustered into archetypes. No scraping, no salary "
    "modeling forced on too-sparse data — see the honesty note below."
)

if not DB_PATH.exists():
    st.error(f"No data yet. Run `python ingest.py` first to build {DB_PATH.name}.")
    st.stop()

conn = connect(DB_PATH)
jobs = all_jobs(conn)
jsm = job_skill_matrix(conn)
n_with_skills = sum(1 for skills in jsm.values() if skills)

c1, c2, c3 = st.columns(3)
c1.metric("Jobs fetched", len(jobs))
c2.metric("Jobs with a tracked skill", f"{n_with_skills} ({100*n_with_skills/len(jobs):.0f}%)")
c3.metric("Sources", "Remotive + Arbeitnow")

tab_demand, tab_clusters, tab_niche, tab_honesty = st.tabs(
    ["📈 Skill Demand", "🧩 Job Archetypes", "🔍 Niche-Title Probe", "⚠️ Data & Honesty"]
)

with tab_demand:
    st.subheader("Skill demand — postings mentioning each skill")
    demand = skill_demand(conn)
    df = pd.DataFrame(demand)
    if df.empty:
        st.info("No skills tagged yet.")
    else:
        df["category"] = df["skill"].apply(skill_category)
        top_n = st.slider("Show top N skills", 5, min(40, len(df)), min(20, len(df)))
        fig = px.bar(
            df.head(top_n), x="n_postings", y="skill", color="category",
            orientation="h", height=max(400, top_n * 22),
        )
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, width="stretch")

with tab_clusters:
    st.subheader("Job archetypes (KMeans over skill co-occurrence)")
    n_clusters = st.slider("Number of clusters", 2, 8, 5)
    result = cluster_jobs(jsm, n_clusters=n_clusters)
    if result is None:
        st.warning("Not enough skill-tagged jobs to cluster meaningfully.")
    else:
        job_lookup = {j["id"]: j for j in jobs}
        hover_text = [
            f"{job_lookup[jid]['title']}<br>{job_lookup[jid].get('company') or ''}"
            for jid in result.job_ids
        ]
        fig = go.Figure()
        for c in sorted(set(result.labels)):
            mask = result.labels == c
            top_skills = ", ".join(result.cluster_top_skills.get(c, [])[:3])
            fig.add_trace(go.Scatter(
                x=result.coords_2d[mask, 0], y=result.coords_2d[mask, 1],
                mode="markers", name=f"Cluster {c}: {top_skills}",
                text=[hover_text[i] for i in range(len(hover_text)) if mask[i]],
                hoverinfo="text",
            ))
        fig.update_layout(height=550, xaxis_title="PC1", yaxis_title="PC2")
        st.plotly_chart(fig, width="stretch")

        st.markdown("**Cluster skill profiles:**")
        for c, top_skills in result.cluster_top_skills.items():
            n = int((result.labels == c).sum())
            st.write(f"- **Cluster {c}** (n={n}): {', '.join(top_skills) if top_skills else '—'}")

with tab_niche:
    st.subheader("How common is your target title, really?")
    st.caption(
        "Neither API's search/category filter reliably works server-side "
        "(verified), so this scans every fetched posting's title+description "
        "client-side for the exact phrase."
    )
    default_phrases = "materials informatics, materials science, applied scientist, data scientist, machine learning engineer, AI engineer"
    phrases_input = st.text_input("Phrases to probe (comma-separated)", value=default_phrases)
    phrases = [p.strip() for p in phrases_input.split(",") if p.strip()]
    counts = niche_probe(jobs, phrases)
    probe_df = pd.DataFrame(
        [{"phrase": p, "postings_mentioning": n} for p, n in counts.items()]
    ).sort_values("postings_mentioning", ascending=False)
    st.dataframe(probe_df, width="stretch", hide_index=True)
    zero_hit = [p for p, n in counts.items() if n == 0]
    if zero_hit:
        st.info(
            f"Zero postings mention: {', '.join(zero_hit)}. That's a real "
            "finding about how the target title is phrased in the market, "
            "not a bug -- try adjacent/broader phrasing."
        )

with tab_honesty:
    st.subheader("Data & honesty notes")
    cov = check_salary_coverage(jobs)
    st.metric("Salary field coverage", f"{cov.n_with_salary}/{cov.n_total} ({cov.pct:.1f}%)")
    if cov.sufficient_for_modeling:
        st.success("Coverage is sufficient for salary modeling.")
    else:
        st.warning(
            f"Coverage ({cov.pct:.1f}%) is below the {15.0:.0f}% threshold this "
            "project sets for trusting a salary model. No salary prediction "
            "is shown — the coverage number itself is the finding: Arbeitnow's "
            "public API exposes no salary field at all, and Remotive fills it "
            "inconsistently. Forcing a regression on ~30 confounded points "
            "would produce a number that looks precise and isn't."
        )
    st.markdown(
        """
**Known limitations, stated rather than hidden:**
- Remotive's `search`/`category` query params do not actually filter
  server-side (verified: identical result set regardless of query) —
  likely a free-tier degradation. All keyword filtering here is client-side.
- Skill extraction is word-boundary regex against a curated taxonomy, not
  NER/embeddings — simple and auditable, but it will miss skill mentions
  phrased in ways not in the taxonomy.
- "Go" and "R" are deliberately excluded from the taxonomy: verified
  false-positive collisions with the common word "go" and the German
  gender-neutral suffix "(r)", both extremely frequent in this corpus's
  many German-language Arbeitnow postings.
- This is a snapshot, not a live feed — job-board data is cached daily and
  bundled with the repo rather than re-fetched on every dashboard view, out
  of respect for both APIs' politeness guidelines (Remotive explicitly asks
  for ≤4 requests/day).
"""
    )
