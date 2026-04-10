"""
app/dashboard.py — Streamlit dashboard.

LAYOUT:
  Sidebar    → filters (date range, category, top N)
  Header     → 6 KPI cards
  Tab 1      → Top Skills bar chart
  Tab 2      → Skill trends over time (line chart)
  Tab 3      → Salary by skill (horizontal bar)
  Tab 4      → Company insights (table + bar)
  Tab 5      → Jobs feed (searchable table)
  Tab 6      → Skill co-occurrence heatmap

WHY STREAMLIT?
One Python file = full interactive dashboard. No JavaScript, no HTML.
For a portfolio project this lets you move fast. Hiring managers can
run it with 'streamlit run app/dashboard.py' and see the results in seconds.
"""

import requests
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from datetime import datetime

# ── Config ────────────────────────────────────────────────────────────────────
API_BASE = "http://localhost:8000"

st.set_page_config(
    page_title="ML Job Market Analyzer",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Dark theme CSS ─────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .stApp { background-color: #0D1117; color: #E6EDF3; }
    .metric-card {
        background: #161B22; border: 1px solid #30363D;
        border-radius: 8px; padding: 16px; text-align: center;
    }
    .metric-value { font-size: 28px; font-weight: 700; color: #58A6FF; }
    .metric-label { font-size: 12px; color: #8B949E; margin-top: 4px; }
    [data-testid="stSidebar"] { background-color: #161B22; }
    .stTabs [data-baseweb="tab"] { color: #8B949E; }
    .stTabs [aria-selected="true"] { color: #58A6FF !important; }
</style>
""", unsafe_allow_html=True)

COLORS = {
    "language":      "#58A6FF",
    "framework":     "#3FB950",
    "llm_framework": "#F78166",
    "llm_technique": "#D2A8FF",
    "llm_tool":      "#E3B341",
    "mlops":         "#56D364",
    "devops":        "#79C0FF",
    "cloud":         "#FFA657",
    "data_engineering": "#FF7B72",
    "vector_db":     "#A5D6FF",
    "fundamentals":  "#B083F0",
    "soft_skill":    "#63E6BE",
    "unknown":       "#8B949E",
}

CATEGORY_ORDER = [
    "language", "framework", "llm_framework", "llm_technique", "llm_tool",
    "mlops", "devops", "cloud", "data_engineering", "vector_db"
]

# ── API Helpers ───────────────────────────────────────────────────────────────

@st.cache_data(ttl=60)   # cache for 60 seconds — avoids hammering the API
def fetch(endpoint: str, params: dict = None) -> dict:
    """Fetch JSON from API endpoint with error handling."""
    try:
        r = requests.get(f"{API_BASE}{endpoint}", params=params, timeout=30)
        r.raise_for_status()
        return r.json()
    except requests.ConnectionError:
        return {"error": "API not running. Start it with: uvicorn api.main:app --reload"}
    except Exception as e:
        return {"error": str(e)}


def post(endpoint: str, data: dict) -> dict:
    """POST to API endpoint."""
    try:
        r = requests.post(f"{API_BASE}{endpoint}", json=data, timeout=30)
        return r.json()
    except Exception as e:
        return {"error": str(e)}


# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.image("https://img.shields.io/badge/ML_Job_Analyzer-blue?style=for-the-badge&logo=python")
    st.markdown("---")

    st.subheader("⚙️ Filters")
    days_filter = st.slider("Lookback period (days)", 7, 365, 90)
    top_n       = st.slider("Top N skills to show", 10, 50, 25)
    category_filter = st.selectbox(
        "Skill category",
        options=["All"] + CATEGORY_ORDER,
        index=0
    )

    st.markdown("---")
    st.subheader("🚀 Pipeline Control")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("▶ Seed Data", use_container_width=True, help="Load mock data for demo"):
            result = post("/pipeline/seed", {})
            st.success(result.get("message", "Seeding started"))
            st.cache_data.clear()

    with col2:
        query_input = st.text_input("Query", value="ML Engineer", label_visibility="collapsed")

    if st.button("🔍 Scrape Live", use_container_width=True, help="Scrape real job postings"):
        result = post("/pipeline/run", {
            "query": query_input,
            "location": "Remote",
            "use_mock": False
        })
        if "error" not in result:
            st.success("Pipeline started! Results appear in ~60s")
        else:
            st.error(result["error"])
        st.cache_data.clear()

    st.markdown("---")

    # Health check
    health = fetch("/health")
    if "error" in health:
        st.error("⚠️ API offline")
    else:
        if health.get("pipeline_running"):
            st.warning("⏳ Pipeline running...")
        else:
            st.success("✅ API online")
        if health.get("last_pipeline_run"):
            st.caption(f"Last run: {health['last_pipeline_run'][:19]}")


# ── Header ─────────────────────────────────────────────────────────────────────

st.title("🤖 ML Job Market Analyzer")
st.caption(f"Real-time ML job market intelligence | Updated {datetime.now().strftime('%b %d, %Y')}")

# KPI Cards
overview = fetch("/overview")
if "error" not in overview:
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    cards = [
        (c1, overview.get("total_jobs", 0),      "Total Jobs",        "📋"),
        (c2, overview.get("total_skills", 0),     "Unique Skills",     "🧠"),
        (c3, overview.get("total_companies", 0),  "Companies",         "🏢"),
        (c4, f"{overview.get('remote_pct', 0)}%", "Remote",            "🌍"),
        (c5, overview.get("recent_jobs", 0),      "Added This Week",   "🆕"),
        (c6, f"${overview.get('avg_salary', 0):,.0f}", "Avg Salary",   "💰"),
    ]
    for col, value, label, icon in cards:
        with col:
            st.markdown(f"""
            <div class="metric-card">
                <div style="font-size:20px">{icon}</div>
                <div class="metric-value">{value}</div>
                <div class="metric-label">{label}</div>
            </div>""", unsafe_allow_html=True)
else:
    st.error(f"⚠️ {overview['error']}")
    st.info("Start the API: `uvicorn api.main:app --reload` then seed data with the sidebar button.")
    st.stop()

st.markdown("<br>", unsafe_allow_html=True)

# ── Tabs ──────────────────────────────────────────────────────────────────────

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 Top Skills", "📈 Trends", "💰 Salary", "🏢 Companies", "📋 Jobs Feed"
])

# ── Tab 1: Top Skills ─────────────────────────────────────────────────────────
with tab1:
    st.subheader("Most In-Demand Skills")
    st.caption("Based on frequency across all scraped job descriptions")

    params = {
        "top_n": top_n, "days": days_filter,
        "category": category_filter if category_filter != "All" else None
    }
    data = fetch("/skills/top", {k: v for k, v in params.items() if v})

    if "skills" in data and data["skills"]:
        df = pd.DataFrame(data["skills"])

        col_chart, col_table = st.columns([3, 1])

        with col_chart:
            # Color bars by category
            df["color"] = df["category"].map(COLORS).fillna("#8B949E")
            fig = px.bar(
                df.sort_values("count"),
                x="count", y="skill",
                orientation="h",
                color="category",
                color_discrete_map=COLORS,
                labels={"count": "Job Postings", "skill": ""},
                title=f"Top {len(df)} Skills — Last {days_filter} Days",
                height=max(400, len(df) * 22),
            )
            fig.update_layout(
                plot_bgcolor="#161B22", paper_bgcolor="#0D1117",
                font=dict(color="#E6EDF3"),
                showlegend=True,
                legend=dict(bgcolor="#161B22", bordercolor="#30363D"),
                xaxis=dict(gridcolor="#30363D"),
                yaxis=dict(gridcolor="rgba(0,0,0,0)"),
            )
            # Add percentage labels
            fig.update_traces(
                text=df.sort_values("count")["pct_of_jobs"].apply(lambda x: f"{x:.0f}%"),
                textposition="outside"
            )
            st.plotly_chart(fig, use_container_width=True)

        with col_table:
            st.dataframe(
                df[["skill", "count", "pct_of_jobs"]].rename(columns={
                    "pct_of_jobs": "% of jobs"
                }),
                hide_index=True,
                height=500,
            )

        # Category breakdown pie
        st.subheader("Skills by Category")
        cat_df = df.groupby("category")["count"].sum().reset_index()
        fig2 = px.pie(
            cat_df, names="category", values="count",
            color="category", color_discrete_map=COLORS,
            hole=0.4,
        )
        fig2.update_layout(
            plot_bgcolor="#161B22", paper_bgcolor="#0D1117",
            font=dict(color="#E6EDF3"),
        )
        st.plotly_chart(fig2, use_container_width=True)
    else:
        st.info("No skill data yet. Use the sidebar to seed data or run the pipeline.")


# ── Tab 2: Trends ─────────────────────────────────────────────────────────────
with tab2:
    st.subheader("Skill Demand Over Time")
    st.caption("Weekly job postings mentioning each skill")

    default_skills = "Python,PyTorch,LangChain,Docker,RAG,HuggingFace"
    selected_skills = st.text_input(
        "Skills to track (comma-separated)",
        value=default_skills,
        help="Enter canonical skill names from the taxonomy"
    )

    trend_data = fetch("/skills/trends", {"skills": selected_skills, "days": days_filter})

    if "trends" in trend_data and trend_data["trends"]:
        trends_dict = trend_data["trends"]
        skills_cols = trend_data.get("skills", [])

        if trends_dict and skills_cols:
            df_trend = pd.DataFrame.from_dict(trends_dict, orient="index")
            df_trend.index = pd.to_datetime(df_trend.index)
            df_trend = df_trend.sort_index()

            fig3 = go.Figure()
            for skill in df_trend.columns:
                fig3.add_trace(go.Scatter(
                    x=df_trend.index,
                    y=df_trend[skill],
                    name=skill,
                    mode="lines+markers",
                    line=dict(width=2),
                ))

            fig3.update_layout(
                plot_bgcolor="#161B22", paper_bgcolor="#0D1117",
                font=dict(color="#E6EDF3"),
                xaxis=dict(gridcolor="#30363D", title="Week"),
                yaxis=dict(gridcolor="#30363D", title="Job Count"),
                legend=dict(bgcolor="#161B22"),
                title="Weekly Skill Demand Trends",
                height=450,
            )
            st.plotly_chart(fig3, use_container_width=True)

            # Fastest growing skills
            if len(df_trend) >= 4:
                st.subheader("📈 Fastest Growing Skills")
                first_half = df_trend.iloc[:len(df_trend)//2].mean()
                second_half = df_trend.iloc[len(df_trend)//2:].mean()
                growth = ((second_half - first_half) / first_half.replace(0, 1) * 100).sort_values(ascending=False)
                growth_df = growth.reset_index()
                growth_df.columns = ["Skill", "Growth %"]
                growth_df["Growth %"] = growth_df["Growth %"].round(1)
                col1, col2 = st.columns(2)
                with col1:
                    st.markdown("**🚀 Growing**")
                    st.dataframe(growth_df[growth_df["Growth %"] > 0].head(5), hide_index=True)
                with col2:
                    st.markdown("**📉 Declining**")
                    st.dataframe(growth_df[growth_df["Growth %"] <= 0].tail(5), hide_index=True)
    else:
        st.info("Not enough data for trend analysis. Seed more data with different date ranges.")


# ── Tab 3: Salary ─────────────────────────────────────────────────────────────
with tab3:
    st.subheader("Average Salary by Skill")
    st.caption("Only includes jobs with posted salary data")

    salary_data = fetch("/skills/salary", {"top_n": top_n})

    if "data" in salary_data and salary_data["data"]:
        df_sal = pd.DataFrame(salary_data["data"])

        fig4 = px.bar(
            df_sal.sort_values("avg_salary"),
            x="avg_salary", y="skill",
            orientation="h",
            color="avg_salary",
            color_continuous_scale="Blues",
            labels={"avg_salary": "Avg Annual Salary (USD)", "skill": ""},
            text="avg_salary",
            height=max(400, len(df_sal) * 26),
            title="Skills That Pay More",
        )
        fig4.update_traces(texttemplate="$%{text:,.0f}", textposition="outside")
        fig4.update_layout(
            plot_bgcolor="#161B22", paper_bgcolor="#0D1117",
            font=dict(color="#E6EDF3"),
            xaxis=dict(gridcolor="#30363D"),
            coloraxis_showscale=False,
        )
        st.plotly_chart(fig4, use_container_width=True)

        col1, col2 = st.columns(2)
        with col1:
            st.metric(
                "Highest paying skill",
                df_sal.iloc[0]["skill"],
                f"${df_sal.iloc[0]['avg_salary']:,.0f}"
            )
        with col2:
            st.metric(
                "Most data points",
                df_sal.loc[df_sal["job_count"].idxmax(), "skill"],
                f"{df_sal['job_count'].max()} jobs"
            )
    else:
        st.info("Salary data requires jobs with posted salaries. More data needed.")


# ── Tab 4: Companies ──────────────────────────────────────────────────────────
with tab4:
    st.subheader("Top Hiring Companies")
    company_data = fetch("/companies", {"top_n": 20, "days": days_filter})

    if "companies" in company_data and company_data["companies"]:
        df_co = pd.DataFrame(company_data["companies"])

        col_bar, col_table = st.columns([2, 1])

        with col_bar:
            fig5 = px.bar(
                df_co.head(15).sort_values("job_count"),
                x="job_count", y="company",
                orientation="h",
                color="remote_pct",
                color_continuous_scale="Greens",
                labels={"job_count": "Open Positions", "company": "", "remote_pct": "% Remote"},
                title=f"Top Companies Hiring ML — Last {days_filter} Days",
                height=450,
            )
            fig5.update_layout(
                plot_bgcolor="#161B22", paper_bgcolor="#0D1117",
                font=dict(color="#E6EDF3"),
                xaxis=dict(gridcolor="#30363D"),
            )
            st.plotly_chart(fig5, use_container_width=True)

        with col_table:
            st.dataframe(
                df_co[["company", "job_count", "remote_pct"]].rename(columns={
                    "job_count": "Jobs",
                    "remote_pct": "% Remote"
                }),
                hide_index=True,
                height=450,
            )
    else:
        st.info("No company data yet.")


# ── Tab 5: Jobs Feed ──────────────────────────────────────────────────────────
with tab5:
    st.subheader("Recent Job Listings")

    search_query = st.text_input("🔍 Search by title or company", placeholder="e.g. NLP Engineer")
    jobs_data = fetch("/jobs", {"limit": 100, "query": search_query})

    if "jobs" in jobs_data and jobs_data["jobs"]:
        df_jobs = pd.DataFrame(jobs_data["jobs"])

        # Format for display
        display_cols = ["title", "company", "location", "is_remote", "salary_min", "salary_max", "source"]
        available_cols = [c for c in display_cols if c in df_jobs.columns]

        df_display = df_jobs[available_cols].copy()
        if "is_remote" in df_display:
            df_display["is_remote"] = df_display["is_remote"].map({True: "✅", False: "❌", 1: "✅", 0: "❌"})
        if "salary_min" in df_display:
            df_display["salary_min"] = df_display["salary_min"].apply(
                lambda x: f"${x:,.0f}" if pd.notna(x) and x > 0 else "—"
            )
        if "salary_max" in df_display:
            df_display["salary_max"] = df_display["salary_max"].apply(
                lambda x: f"${x:,.0f}" if pd.notna(x) and x > 0 else "—"
            )

        st.dataframe(
            df_display.rename(columns={
                "is_remote": "Remote", "salary_min": "Min Salary", "salary_max": "Max Salary"
            }),
            use_container_width=True,
            hide_index=True,
            height=500,
        )
        st.caption(f"Showing {len(df_jobs)} jobs")
    else:
        st.info("No jobs found. Run the pipeline to scrape job postings.")


# ── Footer ────────────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown(
    "<div style='text-align:center; color:#8B949E; font-size:12px'>"
    "Built with Python · LangChain · FastAPI · Streamlit · SQLAlchemy · MLflow"
    "</div>",
    unsafe_allow_html=True
)
