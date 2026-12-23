import textwrap
# TOUCHLINE//IQ - Bundesliga Match Intelligence

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from sqlalchemy import text
from src.db import engine
from queries import (
    get_filter_options,
    get_overview_metrics,
    get_season_trend,
    get_standings,
    get_recent_matches,
    get_database_counts,
    get_match_centre_matchdays,
    get_match_centre_teams,
    get_match_centre_metrics,
    get_match_centre_matches,
    get_match_goal_timeline,
    get_elo_rankings,
    get_elo_history,
    get_simulation_snapshots,
    get_season_simulation,
    get_goal_overview,
    get_goal_timing,
    get_top_scorers,
    get_team_goal_stats,
    get_goal_records,
    get_dq_summary,
    get_latest_dq_results,
    get_etl_summary,
    get_etl_history,
    get_data_inventory,
    get_rejected_goal_records,
    get_standings_quality,
    get_standings_quality_issues,
)

st.set_page_config(
    page_title="TOUCHLINE//IQ | Bundesliga Intelligence",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700;800;900&family=DM+Sans:wght@400;500;600;700;800&display=swap');

:root {
    --paper: #F6F5F0;
    --ink: #171916;
    --muted: #777C73;
    --orange: #F04B27;
    --lime: #D8F36A;
    --blue: #3159D9;
    --green: #237A4B;
    --line: #E4E3DC;
}

.stApp {
    background: var(--paper);
    color: var(--ink);
    font-family: 'DM Sans', sans-serif;
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stSidebar"] {
    background: #20251F;
    border-right: 0;
}
[data-testid="stSidebar"] * { color: #F7F7F1; }

/* TOUCHLINE//IQ - Sidebar selectbox styling */
[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] > div {
    background: #2B3029 !important;
    background-color: #2B3029 !important;
    border: 1px solid #596154 !important;
    border-radius: 9px !important;
    box-shadow: none !important;
}

[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] > div > div {
    background: transparent !important;
}

[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"],
[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] * {
    color: #F7F7F1 !important;
}

[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] input {
    color: #F7F7F1 !important;
    -webkit-text-fill-color: #F7F7F1 !important;
}

[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] svg {
    fill: #F7F7F1 !important;
    color: #F7F7F1 !important;
}

[data-baseweb="popover"] [role="listbox"] {
    background: #252B24 !important;
}

[data-baseweb="popover"] [role="option"] {
    background: #252B24 !important;
    color: #F7F7F1 !important;
}

[data-baseweb="popover"] [role="option"]:hover {
    background: #394238 !important;
    color: #D8F36A !important;
}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
    color: #D4D8CF;
}
.block-container {
    max-width: 1500px;
    padding-top: 1.8rem;
    padding-bottom: 3rem;
}
.brand {
    font-family: 'Barlow Condensed', sans-serif;
    font-size: 2.4rem;
    font-weight: 900;
    letter-spacing: -1.5px;
    color: #F7F7F1;
    line-height: 1;
}
.brand span { color: #F04B27; }
.brand-sub {
    font-size: .65rem;
    letter-spacing: 2px;
    color: #AEB6A9;
    margin-top: 7px;
    text-transform: uppercase;
}
.eyebrow {
    color: var(--orange);
    font-size: .72rem;
    font-weight: 800;
    letter-spacing: 2px;
    text-transform: uppercase;
}
.hero {
    background: #20251F;
    color: white;
    border-radius: 18px;
    padding: 27px 30px;
    position: relative;
    overflow: hidden;
    margin: 4px 0 22px 0;
}
.hero:after {
    content: '90+';
    position: absolute;
    right: 28px;
    top: -28px;
    font-family: 'Barlow Condensed', sans-serif;
    font-size: 9rem;
    font-weight: 900;
    color: rgba(216,243,106,.10);
    transform: rotate(-8deg);
}
.hero h1 {
    font-family: 'Barlow Condensed', sans-serif;
    font-size: clamp(2.4rem, 5vw, 4rem);
    line-height: .95;
    margin: 10px 0 9px 0;
    color: white;
    letter-spacing: -1px;
}
.hero p {
    color: #C7CEC1;
    margin: 0;
    font-size: .9rem;
}
.hero-tag {
    display: inline-block;
    background: var(--lime);
    color: #20251F;
    padding: 5px 10px;
    border-radius: 4px;
    font-size: .65rem;
    font-weight: 900;
    letter-spacing: 1.4px;
}
.section-head {
    font-family: 'Barlow Condensed', sans-serif;
    font-size: 1.65rem;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: .3px;
    margin: 13px 0 3px 0;
}
.section-sub {
    color: var(--muted);
    font-size: .78rem;
    margin-bottom: 12px;
}
.metric-card {
    background: #FFFFFF;
    border: 1px solid var(--line);
    border-radius: 13px;
    padding: 16px 18px;
    min-height: 112px;
    box-shadow: 0 3px 12px rgba(20,25,20,.025);
}
.metric-label {
    color: #73786F;
    font-size: .68rem;
    font-weight: 800;
    letter-spacing: 1.2px;
    text-transform: uppercase;
}
.metric-value {
    color: #171916;
    font-family: 'Barlow Condensed', sans-serif;
    font-size: 2.45rem;
    font-weight: 800;
    line-height: 1.12;
    margin-top: 6px;
}
.metric-foot {
    color: #858A81;
    font-size: .68rem;
    margin-top: 4px;
}
.panel {
    background: #FFFFFF;
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 17px 18px 8px 18px;
}
div[data-testid="stDataFrame"] {
    border: 1px solid var(--line);
    border-radius: 10px;
    overflow: hidden;
}
.stButton button {
    border-radius: 8px;
    font-weight: 700;
}
hr { border-color: var(--line); }
footer { visibility: hidden; }
/* FINAL SIDEBAR SELECTBOX OVERRIDE */
[data-testid="stSidebar"] [data-testid="stSelectbox"] div[data-baseweb="select"] > div,
[data-testid="stSidebar"] [data-testid="stSelectbox"] div[data-baseweb="select"] [role="combobox"] {
    background: #2B3029 !important;
    background-color: #2B3029 !important;
    color: #FFFFFF !important;
    border: 1px solid #697363 !important;
    border-radius: 9px !important;
    box-shadow: none !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

[data-testid="stSidebar"] [data-testid="stSelectbox"] div[data-baseweb="select"] span,
[data-testid="stSidebar"] [data-testid="stSelectbox"] div[data-baseweb="select"] input,
[data-testid="stSidebar"] [data-testid="stSelectbox"] div[data-baseweb="select"] svg {
    color: #FFFFFF !important;
    fill: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

[data-testid="stSidebar"] [data-testid="stSelectbox"] div[data-baseweb="select"] input {
    background: transparent !important;
}

[data-baseweb="popover"] [role="listbox"] {
    background: #252B24 !important;
    border: 1px solid #596154 !important;
}

[data-baseweb="popover"] [role="option"] {
    background: #252B24 !important;
    color: #FFFFFF !important;
}

[data-baseweb="popover"] [role="option"]:hover,
[data-baseweb="popover"] [aria-selected="true"] {
    background: #394238 !important;
    color: #D8F36A !important;
}
/* END FINAL SIDEBAR SELECTBOX OVERRIDE */

/* FORCE DARK SIDEBAR DROPDOWNS */
[data-testid="stSidebar"] [data-testid="stSelectbox"] div[data-baseweb="select"],
[data-testid="stSidebar"] [data-testid="stSelectbox"] div[data-baseweb="select"] *,
[data-testid="stSidebar"] [data-testid="stSelectbox"] [role="combobox"],
[data-testid="stSidebar"] [data-testid="stSelectbox"] [role="combobox"] * {
    background-color: #2B3029 !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    border-color: #697363 !important;
}

[data-testid="stSidebar"] [data-testid="stSelectbox"] div[data-baseweb="select"] {
    border: 1px solid #697363 !important;
    border-radius: 9px !important;
}

[data-testid="stSidebar"] [data-testid="stSelectbox"] input {
    background: transparent !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    caret-color: #D8F36A !important;
}

[data-testid="stSidebar"] [data-testid="stSelectbox"] svg {
    fill: #FFFFFF !important;
    color: #FFFFFF !important;
}

[data-baseweb="popover"] *,
[data-baseweb="menu"] * {
    background-color: #252B24 !important;
    color: #FFFFFF !important;
}

[data-baseweb="popover"] [role="option"]:hover {
    background-color: #394238 !important;
    color: #D8F36A !important;
}
/* END FORCE DARK SIDEBAR DROPDOWNS */

</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=300, show_spinner=False)
def cached_filter_options():
    return get_filter_options()


@st.cache_data(ttl=300, show_spinner=False)
def cached_metrics(league, season):
    return get_overview_metrics(league, season)


@st.cache_data(ttl=300, show_spinner=False)
def cached_trend(league):
    return get_season_trend(league)


@st.cache_data(ttl=300, show_spinner=False)
def cached_standings(league, season):
    return get_standings(league, season)


@st.cache_data(ttl=300, show_spinner=False)
def cached_matches(league, season):
    return get_recent_matches(league, season)


@st.cache_data(ttl=300, show_spinner=False)
def cached_counts():
    return get_database_counts()


def metric_card(label, value, foot, accent):
    st.markdown(f"""
    <div class="metric-card" style="border-top:4px solid {accent}">
        <div class="metric-label">{label}</div>
        <div class="metric-value">{value}</div>
        <div class="metric-foot">{foot}</div>
    </div>
    """, unsafe_allow_html=True)


def section_heading(title, subtitle=""):
    st.markdown(f"""
    <div class="section-head">{title}</div>
    <div class="section-sub">{subtitle}</div>
    """, unsafe_allow_html=True)


def style_plot(fig, height=370):
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#FFFFFF",
        font=dict(family="DM Sans", color="#30352F", size=12),
        margin=dict(l=65, r=25, t=45, b=65),
        legend=dict(orientation="h", y=1.12, x=0),
        hoverlabel=dict(bgcolor="#20251F", font_color="white"),
    )
    fig.update_xaxes(
        showgrid=False, linecolor="#BDBDB5",
        tickfont=dict(color="#30352F", size=11),
        title_font=dict(color="#171916", size=13),
        title_standoff=14, showline=True,
    )
    fig.update_yaxes(
        gridcolor="#EAE9E3", zerolinecolor="#DAD9D1",
        tickfont=dict(color="#30352F", size=11),
        title_font=dict(color="#171916", size=13),
        title_standoff=14, showline=False,
    )
    return fig





@st.cache_data(ttl=300, show_spinner=False)
def cached_team_performance(league, season):
    from queries import get_team_performance
    return get_team_performance(league, season)


@st.cache_data(ttl=300, show_spinner=False)
def cached_team_home_away(league, season, team_id):
    from queries import get_team_home_away
    return get_team_home_away(league, season, team_id)


@st.cache_data(ttl=300, show_spinner=False)
def cached_team_progress(league, season, team_id):
    from queries import get_team_matchday_progress
    return get_team_matchday_progress(league, season, team_id)



@st.cache_data(ttl=300, show_spinner=False)
def cached_elo_rankings(league, season):
    return get_elo_rankings(league, season)


@st.cache_data(ttl=300, show_spinner=False)
def cached_elo_history(league, season, team_id):
    return get_elo_history(league, season, team_id)




@st.cache_data(ttl=300, show_spinner=False)
def cached_simulation_snapshots(league, season):
    return get_simulation_snapshots(league, season)


@st.cache_data(ttl=300, show_spinner=False)
def cached_season_simulation(league, season, matchday):
    return get_season_simulation(league, season, matchday)


def render_season_simulator(league, season, league_name, season_label):

    st.markdown(
        '<div class="eyebrow">TOUCHLINE//IQ / MONTE CARLO MODEL</div>',
        unsafe_allow_html=True
    )
    st.title("SEASON SIMULATOR")
    st.caption(
        f"{league_name} ? {season_label} ? Probabilistic season outcome projections"
    )

    snapshots = cached_simulation_snapshots(league, season)

    if snapshots.empty:
        st.warning("No simulation snapshots are available for this league and season.")
        return

    snapshots = snapshots.copy()
    snapshots["as_of_matchday"] = pd.to_numeric(
        snapshots["as_of_matchday"], errors="coerce"
    )
    snapshots = snapshots.dropna(subset=["as_of_matchday"])

    if snapshots.empty:
        st.warning("No valid simulation snapshots were found.")
        return

    available_days = sorted(
        snapshots["as_of_matchday"].astype(int).unique().tolist()
    )

    selected_matchday = st.selectbox(
        "SIMULATION SNAPSHOT",
        available_days,
        index=len(available_days) - 1,
        format_func=lambda x: f"After Matchday {x}",
        key="season_simulator_snapshot"
    )

    data = cached_season_simulation(
        league, season, int(selected_matchday)
    )

    if data.empty:
        st.warning("No team-level simulation results found for this snapshot.")
        return

    data = data.copy()

    numeric_columns = [
        "expected_points",
        "p_title",
        "p_top4",
        "p_relegation",
        "n_sims"
    ]

    for column in numeric_columns:
        data[column] = pd.to_numeric(data[column], errors="coerce")

    data = data.dropna(
        subset=["expected_points", "p_title", "p_top4", "p_relegation"]
    )

    if data.empty:
        st.warning("Simulation results contain no usable probability values.")
        return

    data["title_pct"] = data["p_title"] * 100
    data["top4_pct"] = data["p_top4"] * 100
    data["relegation_pct"] = data["p_relegation"] * 100

    title_leader = data.loc[data["p_title"].idxmax()]
    top4_leader = data.loc[data["p_top4"].idxmax()]
    relegation_leader = data.loc[data["p_relegation"].idxmax()]
    points_leader = data.loc[data["expected_points"].idxmax()]

    snapshot_info = snapshots[
        snapshots["as_of_matchday"].astype(int) == int(selected_matchday)
    ].iloc[0]

    st.markdown(
        f"""
        <div style="
            background:#20251F;
            color:#F7F7F1;
            padding:18px 22px;
            border-left:5px solid #D8F36A;
            margin:12px 0 22px 0;
            border-radius:4px;">
            <div style="font-size:11px;letter-spacing:2px;color:#D8F36A;">
                MODEL SNAPSHOT
            </div>
            <div style="font-size:22px;font-weight:800;margin-top:5px;">
                AFTER MATCHDAY {int(selected_matchday)}
            </div>
            <div style="font-size:12px;color:#C5C9C0;margin-top:5px;">
                {int(snapshot_info["n_sims"]):,} Monte Carlo simulations
                ? {len(data)} clubs evaluated
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "TITLE FAVOURITE",
        title_leader["short_name"],
        f'{title_leader["title_pct"]:.1f}% chance'
    )

    c2.metric(
        "TOP 4 FAVOURITE",
        top4_leader["short_name"],
        f'{top4_leader["top4_pct"]:.1f}% chance'
    )

    c3.metric(
        "RELEGATION RISK",
        relegation_leader["short_name"],
        f'{relegation_leader["relegation_pct"]:.1f}% chance'
    )

    c4.metric(
        "PROJECTED POINTS LEADER",
        points_leader["short_name"],
        f'{points_leader["expected_points"]:.1f} expected points'
    )

    st.divider()

    # Title probability
    left, right = st.columns(2)

    with left:
        st.subheader("TITLE CONTENDERS")
        st.caption("Probability of finishing as league champion")

        title_chart = data.nlargest(10, "p_title").sort_values("title_pct")

        fig_title = px.bar(
            title_chart,
            x="title_pct",
            y="team_name",
            orientation="h",
            text="title_pct",
            color="title_pct",
            color_continuous_scale=["#B7C9BE", "#174B38", "#F28C28"]
        )

        fig_title.update_traces(
            texttemplate="%{text:.1f}%",
            textposition="outside",
            cliponaxis=False
        )

        fig_title.update_layout(
            height=420,
            showlegend=False,
            coloraxis_showscale=False,
            xaxis_title="Title Probability (%)",
            yaxis_title="",
            margin=dict(l=10, r=45, t=15, b=10)
        )

        st.plotly_chart(fig_title, width="stretch")

    with right:
        st.subheader("TOP FOUR PROJECTION")
        st.caption("Probability of securing a top-four finish")

        top4_chart = data.nlargest(10, "p_top4").sort_values("top4_pct")

        fig_top4 = px.bar(
            top4_chart,
            x="top4_pct",
            y="team_name",
            orientation="h",
            text="top4_pct",
            color="top4_pct",
            color_continuous_scale=["#B7C9BE", "#3159D9", "#174B38"]
        )

        fig_top4.update_traces(
            texttemplate="%{text:.1f}%",
            textposition="outside",
            cliponaxis=False
        )

        fig_top4.update_layout(
            height=420,
            showlegend=False,
            coloraxis_showscale=False,
            xaxis_title="Top Four Probability (%)",
            yaxis_title="",
            margin=dict(l=10, r=45, t=15, b=10)
        )

        st.plotly_chart(fig_top4, width="stretch")

    st.divider()

    # Relegation risk and projected points
    left, right = st.columns(2)

    with left:
        st.subheader("RELEGATION WATCH")
        st.caption("Clubs with the highest projected relegation probability")

        risk_chart = data.nlargest(
            10, "p_relegation"
        ).sort_values("relegation_pct")

        fig_risk = px.bar(
            risk_chart,
            x="relegation_pct",
            y="team_name",
            orientation="h",
            text="relegation_pct",
            color="relegation_pct",
            color_continuous_scale=["#F4C7A1", "#F04B27", "#8D2418"]
        )

        fig_risk.update_traces(
            texttemplate="%{text:.1f}%",
            textposition="outside",
            cliponaxis=False
        )

        fig_risk.update_layout(
            height=420,
            showlegend=False,
            coloraxis_showscale=False,
            xaxis_title="Relegation Probability (%)",
            yaxis_title="",
            margin=dict(l=10, r=45, t=15, b=10)
        )

        st.plotly_chart(fig_risk, width="stretch")

    with right:
        st.subheader("PROJECTED FINAL POINTS")
        st.caption("Expected points at the end of the season")

        points_chart = data.sort_values("expected_points")

        fig_points = px.bar(
            points_chart,
            x="expected_points",
            y="team_name",
            orientation="h",
            text="expected_points",
            color="expected_points",
            color_continuous_scale=["#B7C9BE", "#174B38", "#D8F36A"]
        )

        fig_points.update_traces(
            texttemplate="%{text:.1f}",
            textposition="outside",
            cliponaxis=False
        )

        fig_points.update_layout(
            height=420,
            showlegend=False,
            coloraxis_showscale=False,
            xaxis_title="Expected Final Points",
            yaxis_title="",
            margin=dict(l=10, r=45, t=15, b=10)
        )

        st.plotly_chart(fig_points, width="stretch")

    st.divider()

    st.subheader("COMPLETE SIMULATION TABLE")
    st.caption(
        "All clubs ranked by projected title probability. "
        "Probabilities represent the selected matchday snapshot."
    )

    display = data.sort_values(
        ["p_title", "expected_points"],
        ascending=[False, False]
    )[
        [
            "team_name",
            "expected_points",
            "title_pct",
            "top4_pct",
            "relegation_pct",
            "n_sims"
        ]
    ].copy()

    display.columns = [
        "Club",
        "Expected Final Points",
        "Title Chance (%)",
        "Top 4 Chance (%)",
        "Relegation Chance (%)",
        "Simulations"
    ]

    for column in [
        "Expected Final Points",
        "Title Chance (%)",
        "Top 4 Chance (%)",
        "Relegation Chance (%)"
    ]:
        display[column] = display[column].round(2)

    st.dataframe(
        display,
        width="stretch",
        hide_index=True
    )

    st.divider()

    st.subheader("HOW THE MODEL WORKS")

    st.markdown("""
    - **Monte Carlo approach:** The model runs thousands of possible
      remaining-season outcomes.
    - **Match strength:** Team attacking and defensive strengths are
      estimated using matches available up to the selected snapshot.
    - **Poisson goal model:** Future match goals are simulated using
      estimated scoring rates.
    - **Current season position:** Existing points and goal difference
      are carried into each simulated season outcome.
    - **Competition outcomes:** Final rankings are evaluated using
      Bundesliga points and goal-difference tiebreakers.
    """)

    st.caption(
        "MODEL NOTE / These are historical season snapshots, not live forecasts. "
        "Probabilities are estimates from the stored simulation run and "
        "are not guarantees of actual outcomes."
    )




@st.cache_data(ttl=300, show_spinner=False)
def cached_goal_overview(league, season):
    return get_goal_overview(league, season)


@st.cache_data(ttl=300, show_spinner=False)
def cached_goal_timing(league, season):
    return get_goal_timing(league, season)


@st.cache_data(ttl=300, show_spinner=False)
def cached_top_scorers(league, season):
    return get_top_scorers(league, season)


@st.cache_data(ttl=300, show_spinner=False)
def cached_team_goal_stats(league, season):
    return get_team_goal_stats(league, season)


@st.cache_data(ttl=300, show_spinner=False)
def cached_goal_records(league, season):
    return get_goal_records(league, season)


def render_goal_intelligence(league, season, league_name, season_label):

    st.markdown(
        '<div class="eyebrow">TOUCHLINE//IQ / SCORING ANALYTICS</div>',
        unsafe_allow_html=True
    )
    st.title("GOAL INTELLIGENCE")
    st.caption(
        f"{league_name} ? {season_label} ? Scoring patterns, players and clubs"
    )

    overview = cached_goal_overview(league, season)

    if overview.empty:
        st.warning("No goal overview data is available for this selection.")
        return

    summary = overview.iloc[0]
    total_goals = int(summary["total_goals"] or 0)
    matches = int(summary["matches"] or 0)

    if total_goals == 0:
        st.info("No recorded goals are available for this league and season.")
        return

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("TOTAL GOALS", f"{total_goals:,}")
    c2.metric("GOALS PER MATCH", f'{float(summary["goals_per_match"] or 0):.2f}')
    c3.metric("MATCHES ANALYSED", f"{matches:,}")
    c4.metric("PENALTY GOALS", f'{int(summary["penalty_goals"] or 0):,}')

    st.divider()

    left, right = st.columns(2)

    with left:
        st.subheader("WHEN GOALS HAPPEN")
        st.caption("Distribution of goals across 15-minute match intervals")

        timing = cached_goal_timing(league, season)
        if timing.empty:
            st.info("Goal timing data is unavailable.")
        else:
            timing = timing[timing["time_period"] != "Unknown"].copy()
            fig_timing = px.bar(
                timing,
                x="time_period",
                y="goals",
                text="goals",
                color="goals",
                color_continuous_scale=["#B7C9BE", "#174B38", "#F04B27"]
            )
            fig_timing.update_traces(textposition="outside", cliponaxis=False)
            fig_timing.update_layout(
                height=370,
                showlegend=False,
                coloraxis_showscale=False,
                xaxis_title="Match Minute",
                yaxis_title="Goals",
                margin=dict(l=10, r=15, t=15, b=10)
            )
            st.plotly_chart(fig_timing, width="stretch")

    with right:
        st.subheader("HALF-TIME SCORING SPLIT")
        st.caption("Goals scored before and after the half-time interval")

        half_data = pd.DataFrame({
            "Half": ["First Half", "Second Half"],
            "Goals": [
                int(summary["first_half_goals"] or 0),
                int(summary["second_half_goals"] or 0)
            ]
        })
        fig_half = px.pie(
            half_data,
            names="Half",
            values="Goals",
            hole=0.58,
            color="Half",
            color_discrete_map={
                "First Half": "#3159D9",
                "Second Half": "#F04B27"
            }
        )
        fig_half.update_traces(
            textposition="outside",
            textinfo="label+percent+value"
        )
        fig_half.update_layout(
            height=370,
            margin=dict(l=10, r=10, t=15, b=10),
            showlegend=False
        )
        st.plotly_chart(fig_half, width="stretch")

    st.divider()

    left, right = st.columns(2)

    with left:
        st.subheader("TOP GOAL SCORERS")
        st.caption("Leading scorers in the selected season")

        scorers = cached_top_scorers(league, season)
        if scorers.empty:
            st.info("No named scorer records are available.")
        else:
            scorer_chart = scorers.head(10).sort_values("goals")
            fig_scorers = px.bar(
                scorer_chart,
                x="goals",
                y="scorer_name",
                orientation="h",
                text="goals",
                hover_data=["team_name", "penalties"],
                color="goals",
                color_continuous_scale=["#B7C9BE", "#174B38", "#D8F36A"]
            )
            fig_scorers.update_traces(
                textposition="outside",
                cliponaxis=False
            )
            fig_scorers.update_layout(
                height=430,
                showlegend=False,
                coloraxis_showscale=False,
                xaxis_title="Goals",
                yaxis_title="",
                margin=dict(l=10, r=35, t=15, b=10)
            )
            st.plotly_chart(fig_scorers, width="stretch")

    with right:
        st.subheader("CLUB SCORING POWER")
        st.caption("Goals scored versus goals conceded")

        team_stats = cached_team_goal_stats(league, season)
        if team_stats.empty:
            st.info("Team scoring statistics are unavailable.")
        else:
            fig_teams = px.scatter(
                team_stats,
                x="goals_scored",
                y="goals_conceded",
                text="team_name",
                size="matches_played",
                hover_data=["scoring_rate"],
                labels={
                    "goals_scored": "Goals Scored",
                    "goals_conceded": "Goals Conceded"
                }
            )
            fig_teams.update_traces(
                textposition="top center",
                marker=dict(
                    color="#F04B27",
                    line=dict(width=1, color="#20251F")
                )
            )
            fig_teams.update_layout(
                height=430,
                margin=dict(l=10, r=10, t=15, b=10)
            )
            st.plotly_chart(fig_teams, width="stretch")

    st.divider()

    st.subheader("CLUB GOAL LEADERBOARD")
    st.caption("Season scoring and defensive record for every club")

    team_stats = cached_team_goal_stats(league, season)
    if not team_stats.empty:
        team_display = team_stats.copy()
        team_display.columns = [
            "Club",
            "Goals Scored",
            "Goals Conceded",
            "Matches Played",
            "Goals per Match"
        ]
        st.dataframe(
            team_display,
            width="stretch",
            hide_index=True
        )

    st.divider()

    st.subheader("GOAL EVENT BREAKDOWN")
    b1, b2, b3, b4 = st.columns(4)
    b1.metric("HOME GOALS", f'{int(summary["home_goals"] or 0):,}')
    b2.metric("AWAY GOALS", f'{int(summary["away_goals"] or 0):,}')
    b3.metric("OWN GOALS", f'{int(summary["own_goals"] or 0):,}')
    b4.metric("EXTRA-TIME GOALS", f'{int(summary["extra_time_goals"] or 0):,}')

    st.divider()

    st.subheader("COMPLETE GOAL RECORDS")
    st.caption("Recorded goal events in the selected league and season")

    records = cached_goal_records(league, season)
    if records.empty:
        st.info("No goal event records found.")
    else:
        display = records.copy()
        display["kickoff_utc"] = pd.to_datetime(
            display["kickoff_utc"], errors="coerce"
        ).dt.strftime("%d %b %Y")
        display = display.rename(columns={
            "matchday": "Matchday",
            "kickoff_utc": "Match Date",
            "minute": "Minute",
            "scorer_name": "Scorer",
            "scoring_team": "Scoring Club",
            "home_team": "Home Club",
            "away_team": "Away Club",
            "home_goals_ft": "Home FT",
            "away_goals_ft": "Away FT",
            "score_home_after": "Home Score After",
            "score_away_after": "Away Score After",
            "is_penalty": "Penalty",
            "is_own_goal": "Own Goal",
            "is_overtime": "Extra Time"
        })
        st.dataframe(
            display,
            width="stretch",
            hide_index=True
        )

    st.caption(
        "MODEL NOTE / Goal events are sourced from fact_goal and matched "
        "to completed fixtures in fact_match. Own goals are excluded from "
        "the individual top-scorer chart."
    )


def render_elo_rankings(league, season, league_name, season_label):

    rankings = cached_elo_rankings(league, season)

    st.markdown(
        '<div class="eyebrow">TOUCHLINE//IQ / PERFORMANCE MODEL</div>',
        unsafe_allow_html=True
    )

    st.title("ELO RANKINGS")
    st.caption(
        f"{league_name} · {season_label} · Club strength based on match results"
    )

    if rankings.empty:
        st.warning("No Elo ranking data available for this selection.")
        return

    rankings = rankings.copy()
    rankings["elo_rating"] = pd.to_numeric(
        rankings["elo_rating"], errors="coerce"
    )

    top_team = rankings.iloc[0]
    average_elo = rankings["elo_rating"].mean()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "TOP RATED CLUB",
        top_team["short_name"]
    )

    col2.metric(
        "HIGHEST ELO",
        f'{top_team["elo_rating"]:.2f}'
    )

    col3.metric(
        "AVERAGE ELO",
        f"{average_elo:.2f}"
    )

    col4.metric(
        "RANKED CLUBS",
        len(rankings)
    )

    st.divider()

    left, right = st.columns([1.15, 1])

    with left:
        st.subheader("POWER RANKINGS")
        st.caption("Top 10 clubs by latest Elo rating")

        top10 = rankings.head(10).sort_values("elo_rating")

        fig = px.bar(
            top10,
            x="elo_rating",
            y="team_name",
            orientation="h",
            text="elo_rating",
            color="elo_rating",
            color_continuous_scale=["#B7C9BE", "#174B38", "#F28C28"]
        )

        fig.update_traces(
            texttemplate="%{text:.1f}",
            textposition="outside",
            cliponaxis=False
        )

        fig.update_layout(
            height=420,
            showlegend=False,
            coloraxis_showscale=False,
            xaxis_title="Elo Rating",
            yaxis_title="",
            margin=dict(l=10, r=45, t=15, b=10)
        )

        st.plotly_chart(fig, width="stretch")

    with right:
        st.subheader("CLUB RATING JOURNEY")
        st.caption("Track how a club's Elo rating changed across matches")

        selected_team = st.selectbox(
            "Select club",
            rankings["team_name"].tolist(),
            key="elo_selected_team"
        )

        selected_row = rankings[
            rankings["team_name"] == selected_team
        ].iloc[0]

        history = cached_elo_history(
            league,
            season,
            int(selected_row["team_id"])
        )

        if history.empty:
            st.info("No rating history available for this club.")
        else:
            history = history.copy()
            history["kickoff_utc"] = pd.to_datetime(
                history["kickoff_utc"]
            )
            history["rating_after"] = pd.to_numeric(
                history["rating_after"], errors="coerce"
            )

            fig_history = px.line(
                history,
                x="kickoff_utc",
                y="rating_after",
                markers=True,
                hover_data=[
                    "matchday",
                    "opponent",
                    "goals_for",
                    "goals_against",
                    "rating_before"
                ],
                labels={
                    "kickoff_utc": "Match Date",
                    "rating_after": "Elo Rating",
                    "matchday": "Matchday",
                    "opponent": "Opponent",
                    "goals_for": "Goals For",
                    "goals_against": "Goals Against"
                }
            )

            fig_history.update_traces(
                line=dict(width=3),
                marker=dict(size=6)
            )

            fig_history.update_layout(
                height=420,
                showlegend=False,
                margin=dict(l=10, r=10, t=15, b=10)
            )

            st.plotly_chart(fig_history, width="stretch")

            rating_change = (
                float(history.iloc[-1]["rating_after"])
                - float(history.iloc[0]["rating_before"])
            )

            st.metric(
                "SEASON RATING CHANGE",
                f"{rating_change:+.2f}"
            )

    st.divider()

    st.subheader("COMPLETE CLUB RANKINGS")
    st.caption("Latest Elo rating after each club's most recent completed match")

    display_rankings = rankings[
        [
            "ranking",
            "team_name",
            "elo_rating",
            "latest_matchday",
            "latest_match_date"
        ]
    ].copy()

    display_rankings.columns = [
        "Rank",
        "Club",
        "Elo Rating",
        "Latest Matchday",
        "Latest Match Date"
    ]

    display_rankings["Latest Match Date"] = pd.to_datetime(
        display_rankings["Latest Match Date"]
    ).dt.strftime("%d %b %Y")

    st.dataframe(
        display_rankings,
        width="stretch",
        hide_index=True
    )

    st.caption(
        "MODEL NOTE / Ratings are sourced from the PostgreSQL elo_rating "
        "table and represent each club's latest completed match in the selected season."
    )

def render_team_intelligence(league, season, league_name, season_label):
    performance = cached_team_performance(league, season)

    if performance.empty:
        st.warning("No team performance records are available for this selection.")
        return

    st.markdown(f"""
    <div class="hero">
        <span class="hero-tag">TEAM ANALYSIS / {season_label}</span>
        <h1>EVERY CLUB.<br>EVERY DETAIL.</h1>
        <p>{league_name} · Attack, defence, results and consistency.</p>
    </div>
    """, unsafe_allow_html=True)

    team_names = performance["team_name"].tolist()

    selected_team = st.selectbox(
        "SELECT TEAM",
        team_names,
        key="team_intelligence_selected_team",
    )

    selected_row = performance[
        performance["team_name"] == selected_team
    ].iloc[0]

    team_id = int(selected_row["team_id"])
    home_away = cached_team_home_away(league, season, team_id)
    progress = cached_team_progress(league, season, team_id)

    st.markdown(
        f'<div class="eyebrow">{selected_team} / PERFORMANCE SNAPSHOT</div>',
        unsafe_allow_html=True,
    )

    k1, k2, k3, k4, k5, k6 = st.columns(6)

    cards = [
        ("POINTS", int(selected_row["official_points"]), "Official table points", "#F04B27"),
        ("WINS", int(selected_row["wins"]), "Matches won", "#3159D9"),
        ("GOALS FOR", int(selected_row["goals_for"]), "Goals scored", "#237A4B"),
        ("GOALS AGAINST", int(selected_row["goals_against"]), "Goals conceded", "#B0CF36"),
        ("GOAL DIFFERENCE", f"{int(selected_row['goal_difference']):+d}", "Scored minus conceded", "#F04B27"),
        ("MATCHES", int(selected_row["played"]), "Completed fixtures", "#3159D9"),
    ]

    for col, card in zip([k1, k2, k3, k4, k5, k6], cards):
        with col:
            metric_card(*card)

    st.markdown("")

    left, right = st.columns([1.15, 1])

    with left:
        section_heading(
            "ATTACK VS DEFENCE",
            "Goals scored and conceded per match. Lower conceded values indicate stronger defence.",
        )

        scatter_data = performance.copy()
        scatter_data["display_label"] = ""

        scatter = px.scatter(
            scatter_data,
            x="goals_for_per_match",
            y="goals_against_per_match",
            text="display_label",
            color="official_points",
            color_continuous_scale=["#D8F36A", "#F04B27"],
            hover_name="team_name",
            hover_data={
                "played": True,
                "goals_for": True,
                "goals_against": True,
                "official_points": True,
                "goals_for_per_match": ":.2f",
                "goals_against_per_match": ":.2f",
            },
            labels={
                "goals_for_per_match": "Goals scored per match",
                "goals_against_per_match": "Goals conceded per match",
                "official_points": "Official points",
            },
        )

        scatter.update_traces(
            textposition="top center",
            textfont=dict(size=9),
            marker=dict(size=12, line=dict(width=1, color="#FFFFFF")),
        )
        selected_point = performance[
            performance["team_name"] == selected_team
        ]

        scatter.add_trace(go.Scatter(
            x=selected_point["goals_for_per_match"],
            y=selected_point["goals_against_per_match"],
            mode="markers+text",
            text=selected_point["team_name"],
            textposition="top left",
            textfont=dict(size=11, color="#171916"),
            marker=dict(
                size=18,
                color="#D8F36A",
                line=dict(width=2, color="#171916"),
            ),
            name="Selected team",
            hovertemplate=(
                "<b>%{text}</b><br>"
                "Goals scored per match: %{x:.2f}<br>"
                "Goals conceded per match: %{y:.2f}"
                "<extra></extra>"
            ),
        ))

        scatter.update_layout(
            coloraxis_colorbar_title="Points",
            showlegend=False,
        )

        st.plotly_chart(
            style_plot(scatter, 420),
            use_container_width=True,
        )

        best_attack = performance.loc[
            performance["goals_for_per_match"].idxmax()
        ]
        best_defence = performance.loc[
            performance["goals_against_per_match"].idxmin()
        ]

        st.caption(
            f"INSIGHT · Best attack: {best_attack['team_name']} "
            f"({best_attack['goals_for_per_match']:.2f}/match). "
            f"Best defence: {best_defence['team_name']} "
            f"({best_defence['goals_against_per_match']:.2f} conceded/match)."
        )

    with right:
        section_heading(
            "HOME VS AWAY",
            "How the selected team performs at home compared with away.",
        )

        if home_away.empty:
            st.warning("Home and away records are unavailable.")
        else:
            venue_chart = home_away.melt(
                id_vars=["venue"],
                value_vars=["wins", "draws", "losses"],
                var_name="Result",
                value_name="Matches",
            )

            venue_chart["Result"] = venue_chart["Result"].map({
                "wins": "Wins",
                "draws": "Draws",
                "losses": "Losses",
            })

            venue_fig = px.bar(
                venue_chart,
                x="venue",
                y="Matches",
                color="Result",
                barmode="group",
                text="Matches",
                color_discrete_map={
                    "Wins": "#F04B27",
                    "Draws": "#B7D83F",
                    "Losses": "#3159D9",
                },
                labels={
                    "venue": "Match location",
                    "Matches": "Number of matches",
                },
            )

            venue_fig.update_traces(
                textposition="outside",
                cliponaxis=False,
                hovertemplate=(
                    "<b>%{x}</b><br>"
                    "%{fullData.name}: %{y} matches"
                    "<extra></extra>"
                ),
            )
            venue_fig.update_layout(
                legend_title_text="Result",
                legend=dict(
                    font=dict(color="#171916", size=12),
                    title=dict(font=dict(color="#171916")),
                ),
                yaxis=dict(rangemode="tozero"),
            )

            st.plotly_chart(
                style_plot(venue_fig, 420),
                use_container_width=True,
            )

            home_row = home_away[home_away["venue"] == "Home"]
            away_row = home_away[home_away["venue"] == "Away"]

            if not home_row.empty and not away_row.empty:
                st.caption(
                    f"INSIGHT · Home points: {int(home_row.iloc[0]['points'])} · "
                    f"Away points: {int(away_row.iloc[0]['points'])}."
                )

    st.markdown("")
    section_heading(
        "THE POINTS RACE",
        "Cumulative league points earned by the selected team as matchdays progress.",
    )

    if progress.empty:
        st.caption("No matchday progression is available for this selection.")
    else:
        progress_fig = go.Figure()

        progress_fig.add_trace(go.Scatter(
            x=progress["matchday"],
            y=progress["cumulative_points"],
            mode="lines+markers",
            line=dict(color="#F04B27", width=3),
            marker=dict(size=7, color="#F04B27"),
            customdata=progress[["matchday_points"]],
            hovertemplate=(
                "<b>Matchday %{x}</b><br>"
                "Points earned this matchday: %{customdata[0]}<br>"
                "Cumulative points: %{y}"
                "<extra></extra>"
            ),
        ))

        progress_fig.update_layout(
            showlegend=False,
            xaxis_title="Matchday",
            yaxis_title="Cumulative league points",
        )
        progress_fig.update_xaxes(dtick=2)
        progress_fig.update_yaxes(rangemode="tozero")

        st.plotly_chart(
            style_plot(progress_fig, 390),
            use_container_width=True,
        )

        st.caption(
            f"INSIGHT · {selected_team} earned "
            f"{int(progress['cumulative_points'].iloc[-1])} points "
            f"across {len(progress)} matchdays with recorded results."
        )

    st.markdown("")
    section_heading(
        "THE LEAGUE FIELD",
        "Compare official points across teams in the selected competition.",
    )

    comparison_default = team_names[:5]
    comparison_teams = st.multiselect(
        "COMPARE TEAMS",
        options=team_names,
        default=comparison_default,
        key="team_intelligence_comparison",
    )

    if comparison_teams:
        comparison = performance[
            performance["team_name"].isin(comparison_teams)
        ].sort_values("official_points", ascending=True)

        comparison_fig = px.bar(
            comparison,
            x="official_points",
            y="team_name",
            orientation="h",
            text="official_points",
            color="official_points",
            color_continuous_scale=["#D8F36A", "#F04B27"],
            hover_data={
                "wins": True,
                "draws": True,
                "losses": True,
                "goals_for": True,
                "goals_against": True,
            },
            labels={
                "official_points": "Official league points",
                "team_name": "Team",
            },
        )

        comparison_fig.update_traces(
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Official points: %{x}<br>"
                "Wins: %{customdata[0]}<br>"
                "Draws: %{customdata[1]}<br>"
                "Losses: %{customdata[2]}"
                "<extra></extra>"
            ),
        )
        comparison_fig.update_layout(
            showlegend=False,
            coloraxis_showscale=False,
        )
        comparison_fig.update_xaxes(rangemode="tozero")

        st.plotly_chart(
            style_plot(comparison_fig, max(330, 48 * len(comparison))),
            use_container_width=True,
        )
    else:
        st.caption("Select at least one team to display the comparison.")

    st.markdown("")
    section_heading(
        "FULL TEAM PERFORMANCE",
        "Match-derived statistics alongside official league points.",
    )

    table = performance[[
        "team_name",
        "played",
        "wins",
        "draws",
        "losses",
        "goals_for",
        "goals_against",
        "goal_difference",
        "calculated_points",
        "official_points",
    ]].copy()

    table = table.rename(columns={
        "team_name": "Team",
        "played": "P",
        "wins": "W",
        "draws": "D",
        "losses": "L",
        "goals_for": "GF",
        "goals_against": "GA",
        "goal_difference": "GD",
        "calculated_points": "Calculated PTS",
        "official_points": "Official PTS",
    })

    st.dataframe(
        table,
        hide_index=True,
        use_container_width=True,
        height=440,
    )

    point_mismatches = int(
        (performance["calculated_points"] != performance["official_points"]).sum()
    )

    if point_mismatches == 0:
        st.caption(
            "DATA CHECK · Calculated match points agree with official standings "
            "for all teams in this selection."
        )
    else:
        st.warning(
            f"DATA CHECK · {point_mismatches} team point totals differ "
            "from official standings. Review the source reconciliation."
        )

    st.markdown("---")
    st.caption(
        "TOUCHLINE//IQ · Team statistics are calculated from completed PostgreSQL fixtures. "
        "Official points are sourced from reconciled table_validation records."
    )



def render_match_centre(league, season, league_name, season_label):

    matchdays = get_match_centre_matchdays(league, season)
    teams = get_match_centre_teams(league, season)

    st.html(f"""
    <div class="hero">
        <span class="hero-tag">MATCH CENTRE / {season_label}</span>
        <h1>EVERY MATCH.<br>EVERY MOMENT.</h1>
        <p>{league_name} · Results, match reports and goal-by-goal action.</p>
    </div>
    """)

    team_lookup = {
        int(row.team_id): row.team_name
        for row in teams.itertuples(index=False)
    }

    matchday_options = [None] + [
        int(value) for value in matchdays["matchday"].tolist()
    ]

    team_options = [None] + list(team_lookup.keys())

    f1, f2 = st.columns(2)

    with f1:
        selected_matchday = st.selectbox(
            "FILTER BY MATCHDAY",
            options=matchday_options,
            format_func=lambda value: (
                "All matchdays"
                if value is None
                else f"Matchday {value}"
            ),
            key="match_centre_matchday",
        )

    with f2:
        selected_team_id = st.selectbox(
            "FILTER BY TEAM",
            options=team_options,
            format_func=lambda value: (
                "All teams"
                if value is None
                else team_lookup[value]
            ),
            key="match_centre_team",
        )

    metrics = get_match_centre_metrics(
        league,
        season,
        selected_matchday,
        selected_team_id,
    )

    matches = get_match_centre_matches(
        league,
        season,
        selected_matchday,
        selected_team_id,
    )

    st.markdown(
        f'<div class="eyebrow">{league_name} / {season_label} / MATCH REPORT</div>',
        unsafe_allow_html=True,
    )

    k1, k2, k3, k4 = st.columns(4)

    metric_cards = [
        (
            "MATCHES",
            int(metrics["matches"]),
            "Completed fixtures",
            "#F04B27",
        ),
        (
            "GOALS",
            int(metrics["goals"]),
            "Goals in selected matches",
            "#3159D9",
        ),
        (
            "GOALS / MATCH",
            f'{float(metrics["goals_per_match"]):.2f}',
            "Average scoring",
            "#237A4B",
        ),
        (
            "HOME WIN RATE",
            f'{float(metrics["home_win_pct"]):.1f}%',
            "Share of home victories",
            "#B0CF36",
        ),
    ]

    for column, card in zip([k1, k2, k3, k4], metric_cards):
        with column:
            metric_card(*card)

    st.markdown("")

    section_heading(
        "THE RESULTS BOARD",
        "Completed fixtures matching your selected competition, season and filters.",
    )

    if matches.empty:
        st.caption("No completed fixtures match the selected filters.")
        return

    display_matches = matches.copy()

    display_matches["Kick-off (IST)"] = (
        pd.to_datetime(display_matches["kickoff_utc"], utc=True)
        .dt.tz_convert("Asia/Kolkata")
        .dt.strftime("%d %b %Y · %I:%M %p")
    )

    display_matches["Score"] = (
        display_matches["home_goals"].astype(int).astype(str)
        + " – "
        + display_matches["away_goals"].astype(int).astype(str)
    )

    display_matches["Venue"] = display_matches.apply(
        lambda row: (
            row["stadium"]
            if not row["city"]
            else f'{row["stadium"]}, {row["city"]}'
        ),
        axis=1,
    )

    results_table = display_matches[[
        "Kick-off (IST)",
        "matchday",
        "home_team",
        "Score",
        "away_team",
        "Venue",
        "result",
    ]].rename(columns={
        "matchday": "Matchday",
        "home_team": "Home team",
        "away_team": "Away team",
        "result": "Result",
    })

    st.dataframe(
        results_table,
        hide_index=True,
        width="stretch",
        height=390,
    )

    st.markdown("")

    section_heading(
        "MATCH REPORT",
        "Choose a fixture to inspect its scoreline and recorded goal events.",
    )

    match_ids = [
        int(value) for value in matches["match_id"].tolist()
    ]

    match_labels = {}

    for row in matches.itertuples(index=False):

        kickoff = pd.to_datetime(
            row.kickoff_utc,
            utc=True,
        ).tz_convert("Asia/Kolkata")

        match_labels[int(row.match_id)] = (
            f'MD {int(row.matchday)} · {row.home_team} '
            f'{int(row.home_goals)}–{int(row.away_goals)} {row.away_team} '
            f'· {kickoff.strftime("%d %b %Y")}'
        )

    selected_match_id = st.selectbox(
        "SELECT A FIXTURE",
        options=match_ids,
        format_func=lambda value: match_labels[value],
        key="match_centre_selected_fixture",
    )

    selected_match = matches.loc[
        matches["match_id"] == selected_match_id
    ].iloc[0]

    home_team = selected_match["home_team"]
    away_team = selected_match["away_team"]

    home_goals = int(selected_match["home_goals"])
    away_goals = int(selected_match["away_goals"])

    st.html(f"""
    <div class="hero" style="padding:22px 26px;margin-top:12px">
        <div class="hero-tag">
            MATCHDAY {int(selected_match["matchday"])} · FULL TIME
        </div>

        <div style="display:grid;
                    grid-template-columns:1fr auto 1fr;
                    align-items:center;
                    gap:18px;
                    margin-top:18px">

            <div style="font-family:'Barlow Condensed';
                        font-size:clamp(1.3rem,3vw,2.2rem);
                        font-weight:800;
                        text-align:left">
                {home_team}
            </div>

            <div style="font-family:'Barlow Condensed';
                        font-size:clamp(2.5rem,5vw,4rem);
                        font-weight:900;
                        white-space:nowrap">
                {home_goals}
                <span style="color:#F04B27">:</span>
                {away_goals}
            </div>

            <div style="font-family:'Barlow Condensed';
                        font-size:clamp(1.3rem,3vw,2.2rem);
                        font-weight:800;
                        text-align:right">
                {away_team}
            </div>

        </div>

        <div style="color:#D4D8CF;font-size:.82rem;margin-top:14px">
            {selected_match["stadium"]} · {selected_match["city"]}
        </div>
    </div>
    """)

    goals = get_match_goal_timeline(selected_match_id)

    section_heading(
        "GOAL-BY-GOAL TIMELINE",
        "Recorded scoring events and the score after each goal.",
    )

    if goals.empty:
        st.caption(
            "No goal-event records are available for this fixture. "
            "The final score remains sourced from the match record."
        )
        return

    timeline = goals.copy()

    timeline["Scorer"] = timeline["scorer_name"].fillna(
        "Unknown scorer"
    )

    timeline["Event"] = "Goal"

    timeline.loc[
        timeline["is_penalty"].fillna(False),
        "Event"
    ] = "Penalty"

    timeline.loc[
        timeline["is_own_goal"].fillna(False),
        "Event"
    ] = "Own goal"

    extra_time_mask = timeline["is_overtime"].fillna(False)

    timeline.loc[
        extra_time_mask,
        "Event"
    ] = timeline.loc[
        extra_time_mask,
        "Event"
    ] + " · Extra time"

    timeline["Score"] = (
        timeline["score_home_after"].astype(int).astype(str)
        + " – "
        + timeline["score_away_after"].astype(int).astype(str)
    )

    timeline["Minute"] = timeline["minute"].apply(
        lambda value: (
            "Minute not recorded"
            if pd.isna(value)
            else f"{int(value)}'"
        )
    )

    timeline["Scoring team"] = timeline["scoring_team"].fillna(
        "Team not recorded"
    )

    chart_goals = timeline.dropna(subset=["minute"]).copy()

    if not chart_goals.empty:

        goal_fig = go.Figure()

        side_styles = {
            "Home": "#F04B27",
            "Away": "#3159D9",
            "Unknown": "#777C73",
        }

        for side in ["Home", "Away", "Unknown"]:

            side_goals = chart_goals[
                chart_goals["scoring_side"] == side
            ]

            if side_goals.empty:
                continue

            goal_fig.add_trace(go.Scatter(
                x=side_goals["minute"],
                y=[side] * len(side_goals),
                mode="markers+text",
                name=side,
                text=side_goals["Scorer"],
                textposition="top center",
                marker=dict(
                    size=13,
                    color=side_styles[side],
                    line=dict(width=1, color="#FFFFFF"),
                ),
                customdata=side_goals[[
                    "Score",
                    "Event",
                    "Scoring team",
                ]],
                hovertemplate=(
                    "<b>%{customdata[2]}</b><br>"
                    "Minute: %{x}'<br>"
                    "Scorer: %{text}<br>"
                    "Event: %{customdata[1]}<br>"
                    "Score: %{customdata[0]}"
                    "<extra></extra>"
                ),
            ))

        max_minute = int(chart_goals["minute"].max())

        goal_fig.update_layout(
            showlegend=False,
            xaxis_title="Match minute",
            yaxis_title="Scoring team",
            yaxis=dict(
                categoryorder="array",
                categoryarray=["Away", "Home", "Unknown"],
            ),
            xaxis=dict(
                range=[0, max(95, max_minute + 5)],
                dtick=15,
            ),
        )

        st.plotly_chart(
            style_plot(goal_fig, 300),
            width="stretch",
        )

    else:
        st.caption(
            "Goal events exist, but their minutes are not recorded, "
            "so a minute-based timeline cannot be plotted."
        )

    goal_table = timeline[[
        "Minute",
        "Scoring team",
        "Scorer",
        "Event",
        "Score",
    ]].rename(columns={
        "Scorer": "Player",
        "Score": "Score after event",
    })

    st.dataframe(
        goal_table,
        hide_index=True,
        width="stretch",
    )

    st.caption(
        "DATA NOTE · Match scores come from fact_match. Goal events come "
        "from fact_goal; an event may be absent if the source did not record it."
    )


# ============================================================
# MODEL & DATA QUALITY
# ============================================================

@st.cache_data(ttl=300, show_spinner=False)
def cached_dq_summary():
    return get_dq_summary()


@st.cache_data(ttl=300, show_spinner=False)
def cached_latest_dq_results():
    return get_latest_dq_results()


@st.cache_data(ttl=300, show_spinner=False)
def cached_etl_summary():
    return get_etl_summary()


@st.cache_data(ttl=300, show_spinner=False)
def cached_etl_history():
    return get_etl_history()


@st.cache_data(ttl=300, show_spinner=False)
def cached_data_inventory():
    return get_data_inventory()


@st.cache_data(ttl=300, show_spinner=False)
def cached_rejected_goal_records():
    return get_rejected_goal_records()


@st.cache_data(ttl=300, show_spinner=False)
def cached_standings_quality(league, season):
    return get_standings_quality(league, season)


@st.cache_data(ttl=300, show_spinner=False)
def cached_standings_quality_issues(league, season):
    return get_standings_quality_issues(league, season)


def render_model_data_quality(league, season, league_name, season_label):

    st.markdown(
        '<div class="eyebrow">TOUCHLINE//IQ / SYSTEM MONITORING</div>',
        unsafe_allow_html=True
    )
    st.title("MODEL & DATA QUALITY")
    st.caption(
        "Pipeline reliability, database integrity, model checks "
        "and standings reconciliation."
    )

    dq = cached_dq_summary()
    etl = cached_etl_summary()
    inventory = cached_data_inventory()

    if dq.empty or etl.empty:
        st.warning("Quality monitoring data is not available.")
        return

    d = dq.iloc[0]
    e = etl.iloc[0]

    checks = int(d["latest_checks"] or 0)
    passed = int(d["passed"] or 0)
    failed = int(d["failed"] or 0)
    errors = int(d["error_checks"] or 0)
    warnings = int(d["warning_checks"] or 0)

    st.subheader("SYSTEM HEALTH")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("LATEST QUALITY CHECKS", f"{checks:,}")
    c2.metric("PASSED CHECKS", f"{passed:,}")
    c3.metric("FAILED CHECKS", f"{failed:,}")
    c4.metric("QUALITY RUNS", f'{int(d["total_runs"] or 0):,}')

    if failed > 0:
        st.error(
            f"Data quality alert: {failed} checks failed in the latest run."
        )
    elif checks > 0:
        st.success(
            f"All {passed} checks passed in the latest quality run."
        )
    else:
        st.info("No completed data quality checks were found.")

    if d["last_checked"] is not None:
        st.caption(f"Last quality check: {d['last_checked']}")

    st.divider()

    st.subheader("LATEST VALIDATION RESULTS")
    st.caption(
        "Rule-level results from the most recent data quality run."
    )

    dq_results = cached_latest_dq_results()

    if dq_results.empty:
        st.info("No validation results are available.")
    else:
        dq_display = dq_results.copy()
        dq_display["Result"] = dq_display["passed"].map(
            {True: "PASS", False: "FAIL"}
        )
        dq_display = dq_display.rename(columns={
            "rule_name": "Validation Rule",
            "table_name": "Database Table",
            "severity": "Severity",
            "failed_rows": "Failed Rows",
            "checked_at": "Checked At"
        })
        dq_display = dq_display.drop(columns=["passed"])
        st.dataframe(
            dq_display,
            width="stretch",
            hide_index=True
        )

        severity_counts = (
            dq_results.groupby("severity", dropna=False)
            .size()
            .reset_index(name="checks")
        )

        left, right = st.columns([1, 1.4])

        with left:
            st.markdown("**CHECKS BY SEVERITY**")
            fig_severity = px.bar(
                severity_counts,
                x="severity",
                y="checks",
                color="severity",
                text="checks",
                color_discrete_map={
                    "ERROR": "#F04B27",
                    "WARN": "#D8A52B",
                    "INFO": "#3159D9"
                }
            )
            fig_severity.update_traces(textposition="outside")
            fig_severity.update_layout(
                height=300,
                showlegend=False,
                xaxis_title="Severity",
                yaxis_title="Checks",
                margin=dict(l=10, r=10, t=20, b=10)
            )
            st.plotly_chart(fig_severity, width="stretch")

        with right:
            st.markdown("**VALIDATION INTERPRETATION**")
            st.write(
                f"- Error-level rules: **{errors}**"
            )
            st.write(
                f"- Warning-level rules: **{warnings}**"
            )
            st.write(
                f"- Failed checks: **{failed}**"
            )
            st.caption(
                "Severity describes the importance of a rule. "
                "A rule marked ERROR can still pass when no invalid "
                "records are found."
            )

    st.divider()

    st.subheader("ETL PIPELINE MONITOR")
    st.caption(
        "Execution history, load volumes and pipeline status."
    )

    e1, e2, e3, e4 = st.columns(4)
    e1.metric("TOTAL PIPELINE RUNS", f'{int(e["total_runs"] or 0):,}')
    e2.metric("SUCCESSFUL RUNS", f'{int(e["successful_runs"] or 0):,}')
    e3.metric("UNSUCCESSFUL RUNS", f'{int(e["unsuccessful_runs"] or 0):,}')
    e4.metric(
        "LATEST STATUS",
        str(e["latest_status"] or "N/A").upper()
    )

    if str(e["latest_status"]).upper() == "SUCCESS":
        st.success(
            f"Latest pipeline step completed: {e['latest_step']}"
        )
    elif e["latest_status"] is not None:
        st.warning(
            f"Latest pipeline status: {e['latest_status']} "
            f"({e['latest_step']})"
        )

    etl_history = cached_etl_history()

    if not etl_history.empty:
        history_display = etl_history.copy()
        history_display = history_display.rename(columns={
            "pipeline_step": "Pipeline Step",
            "status": "Status",
            "rows_extracted": "Rows Extracted",
            "rows_loaded": "Rows Loaded",
            "started_at": "Started At",
            "finished_at": "Finished At",
            "error_message": "Error"
        })
        st.dataframe(
            history_display,
            width="stretch",
            hide_index=True
        )

        volume = etl_history.copy()
        volume["rows_loaded"] = pd.to_numeric(
            volume["rows_loaded"], errors="coerce"
        ).fillna(0)

        volume = volume.sort_values("started_at").tail(15)

        fig_etl = px.bar(
            volume,
            x="started_at",
            y="rows_loaded",
            color="pipeline_step",
            hover_data=["status", "rows_extracted"],
            labels={
                "started_at": "Pipeline Run",
                "rows_loaded": "Rows Loaded",
                "pipeline_step": "Pipeline Step"
            }
        )
        fig_etl.update_layout(
            height=350,
            margin=dict(l=10, r=10, t=20, b=10)
        )
        st.plotly_chart(fig_etl, width="stretch")

    st.divider()

    st.subheader("STANDINGS RECONCILIATION")
    st.caption(
        f"{league_name} ? {season_label} ? Official standings "
        "compared with internally computed results."
    )

    validation = cached_standings_quality(league, season)

    if not validation.empty:
        v = validation.iloc[0]
        checked = int(v["teams_checked"] or 0)
        matched = int(v["points_matched"] or 0)
        mismatched = int(v["points_mismatched"] or 0)
        full = int(v["fully_reconciled"] or 0)

        v1, v2, v3, v4 = st.columns(4)
        v1.metric("TEAMS CHECKED", f"{checked:,}")
        v2.metric("POINTS MATCHED", f"{matched:,}")
        v3.metric("POINTS MISMATCHED", f"{mismatched:,}")
        v4.metric("FULL RECORD MATCHES", f"{full:,}")

        if checked > 0 and full == checked:
            st.success(
                "All standings records match across points, goals "
                "and W/D/L results."
            )
        elif checked > 0:
            st.warning(
                f"{checked - full} team records need reconciliation."
            )
        else:
            st.info(
                "No standings validation records exist for this selection."
            )

        issues = cached_standings_quality_issues(league, season)

        if issues.empty:
            st.caption("No standings discrepancies detected.")
        else:
            st.markdown("**RECONCILIATION ISSUES**")
            st.dataframe(
                issues,
                width="stretch",
                hide_index=True
            )

    st.divider()

    st.subheader("DATABASE INVENTORY")
    st.caption(
        "Current record volumes across the core analytics tables."
    )

    if not inventory.empty:
        inv_left, inv_right = st.columns([1.2, 1])

        with inv_left:
            fig_inventory = px.bar(
                inventory.sort_values("records"),
                x="records",
                y="table_name",
                orientation="h",
                text="records",
                color="records",
                color_continuous_scale=["#B7C9BE", "#174B38", "#F04B27"]
            )
            fig_inventory.update_traces(
                textposition="outside",
                cliponaxis=False
            )
            fig_inventory.update_layout(
                height=420,
                showlegend=False,
                coloraxis_showscale=False,
                xaxis_title="Records",
                yaxis_title="Database Table",
                margin=dict(l=10, r=35, t=15, b=10)
            )
            st.plotly_chart(fig_inventory, width="stretch")

        with inv_right:
            st.dataframe(
                inventory.rename(columns={
                    "table_name": "Table",
                    "records": "Records"
                }),
                width="stretch",
                hide_index=True
            )

    st.divider()

    st.subheader("REJECTED SOURCE RECORDS")
    rejected = cached_rejected_goal_records()

    if rejected.empty:
        st.success("No rejected goal records found.")
    else:
        st.warning(
            f"{len(rejected)} goal record(s) were rejected during ingestion."
        )
        st.dataframe(
            rejected.rename(columns={
                "goal_id": "Goal ID",
                "match_id": "Match ID",
                "source_file": "Source File",
                "reason": "Rejection Reason",
                "raw_goal": "Raw Source Record"
            }),
            width="stretch",
            hide_index=True
        )

    st.divider()

    st.subheader("MODEL MONITORING NOTES")
    st.markdown("""
    - **Elo integrity:** The quality rules verify that each completed
      match has two team-rating records and that rating updates are
      zero-sum.
    - **Simulation integrity:** Validation rules check probability
      totals, simulation coverage and simulation counts.
    - **Standings reconciliation:** Official standings are compared
      against internally computed points, goals and match outcomes.
    - **Model accuracy:** Predictive accuracy is not reported because
      a ground-truth prediction evaluation dataset is not currently
      available in the database.
    """)

    st.caption(
        "TOUCHLINE//IQ ? Monitoring reflects the latest stored ETL "
        "and validation records. Data refreshes when the cache expires."
    )

def main():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        leagues, seasons = cached_filter_options()

        if not leagues or not seasons:
            st.error("No completed match data found in PostgreSQL.")
            st.stop()

    except Exception as exc:
        st.error("Database connection or dashboard query failed.")
        st.exception(exc)
        st.stop()

    with st.sidebar:
        st.markdown("""
        <div class="brand">TOUCHLINE<span>//</span>IQ</div>
        <div class="brand-sub">Bundesliga Match Intelligence</div>
        """, unsafe_allow_html=True)

        st.markdown("---")
        st.markdown("**COMPETITION CONTROL**")

        league = st.selectbox(
            "League",
            leagues,
            format_func=lambda x: (
                "Bundesliga 1" if x == "bl1" else "Bundesliga 2"
            ),
        )

        season = st.selectbox(
            "Season",
            seasons,
            format_func=lambda x: f"{x}/{str(x + 1)[-2:]}",
        )

        st.markdown("---")

        page = st.radio(
            "NAVIGATION",
            [
                "Overview",
                "Team Intelligence",
                "Match Centre",
                "Elo Rankings",
                "Season Simulator",
                "Goal Intelligence",
                "Model & Data Quality",
            ],
        )

        st.markdown("---")
        st.caption("DATA SOURCE · PostgreSQL")
        st.caption("OPENLIGADB · 2010–2025")
        st.caption("TOUCHLINE//IQ | ANALYTICS")

    league_name = "BUNDESLIGA 1" if league == "bl1" else "BUNDESLIGA 2"
    season_label = f"{season}/{str(season + 1)[-2:]}"

    if page == "Team Intelligence":
        render_team_intelligence(
            league, season, league_name, season_label
        )
        st.stop()

    if page == "Match Centre":
        render_match_centre(
            league, season, league_name, season_label
        )
        st.stop()
    if page == "Elo Rankings":
        render_elo_rankings(
            league, season, league_name, season_label
        )
        st.stop()

    if page == "Season Simulator":
        render_season_simulator(
            league, season, league_name, season_label
        )
        st.stop()

    if page == "Goal Intelligence":
        render_goal_intelligence(
            league, season, league_name, season_label
        )
        st.stop()

    if page == "Model & Data Quality":
        render_model_data_quality(
            league, season, league_name, season_label
        )
        st.stop()

    if page != "Overview":
        st.markdown(
            f'<div class="eyebrow">TOUCHLINE//IQ / {page}</div>',
            unsafe_allow_html=True,
        )
        st.title(page)
        st.info("This page will be implemented in the next development milestone.")
        st.stop()

    metrics = cached_metrics(league, season)
    trend = cached_trend(league)
    standings = cached_standings(league, season)
    recent = cached_matches(league, season)

    league_name = "BUNDESLIGA 1" if league == "bl1" else "BUNDESLIGA 2"
    season_label = f"{season}/{str(season + 1)[-2:]}"

    st.markdown(f"""
    <div class="hero">
        <span class="hero-tag">MATCH INTELLIGENCE / SEASON {season_label}</span>
        <h1>THE GAME.<br>BEHIND THE GAME.</h1>
        <p>{league_name} · Performance, patterns and probability — all in one place.</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown(
        f'<div class="eyebrow">{league_name} / {season_label} / SEASON SNAPSHOT</div>',
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)

    with c1:
        metric_card(
            "Matches played",
            f"{int(metrics['matches']):,}",
            "Completed fixtures",
            "#F04B27",
        )

    with c2:
        metric_card(
            "Goals scored",
            f"{int(metrics['goals']):,}",
            "Across completed matches",
            "#3159D9",
        )

    with c3:
        metric_card(
            "Goals / match",
            f"{float(metrics['goals_per_match'] or 0):.2f}",
            "Average scoring",
            "#237A4B",
        )

    with c4:
        metric_card(
            "Home win rate",
            f"{float(metrics['home_win_pct'] or 0):.1f}%",
            "Share of completed matches",
            "#B0CF36",
        )

    st.markdown("")

    left, right = st.columns([1.25, 1])

    # CHART 1: Season scoring trend
    with left:
        section_heading(
            "HOW GOALS HAVE CHANGED",
            "Average goals scored in one match, season by season.",
        )

        chart_data = trend.dropna(
            subset=["goals_per_match"]
        ).copy()

        chart_data["season_label"] = chart_data[
            "season_start_year"
        ].apply(
            lambda x: f"{int(x)}/{str(int(x) + 1)[-2:]}"
        )

        selected_row = chart_data[
            chart_data["season_start_year"] == season
        ]

        fig = go.Figure()

        fig.add_trace(go.Scatter(
            x=chart_data["season_label"],
            y=chart_data["goals_per_match"],
            mode="lines+markers",
            line=dict(color="#F04B27", width=3),
            marker=dict(size=8, color="#F04B27"),
            customdata=chart_data[["matches", "goals"]],
            hovertemplate=(
                "<b>Season %{x}</b><br>"
                "Average goals per match: %{y:.2f}<br>"
                "Completed matches: %{customdata[0]}<br>"
                "Total goals: %{customdata[1]:,}"
                "<extra></extra>"
            ),
        ))

        if not selected_row.empty:
            current_goals = float(
                selected_row.iloc[0]["goals_per_match"]
            )
            current_label = selected_row.iloc[0]["season_label"]

            fig.add_trace(go.Scatter(
                x=[current_label],
                y=[current_goals],
                mode="markers+text",
                marker=dict(
                    size=15,
                    color="#D8F36A",
                    line=dict(color="#20251F", width=2),
                ),
                text=[f"{current_goals:.2f}"],
                textposition="top center",
                textfont=dict(color="#171916", size=12),
                hovertemplate=(
                    f"<b>Selected season: {current_label}</b><br>"
                    f"Average: {current_goals:.2f} goals per match"
                    "<extra></extra>"
                ),
            ))

        fig.update_layout(
            showlegend=False,
            xaxis_title="Season",
            yaxis_title="Average goals per match",
        )
        fig.update_yaxes(rangemode="tozero")

        st.plotly_chart(
            style_plot(fig, 390),
            use_container_width=True,
        )

        if not chart_data.empty:
            highest = chart_data.loc[
                chart_data["goals_per_match"].idxmax()
            ]
            lowest = chart_data.loc[
                chart_data["goals_per_match"].idxmin()
            ]

            st.caption(
                f"INSIGHT · Highest scoring: {highest['season_label']} "
                f"({highest['goals_per_match']:.2f} goals/match). "
                f"Lowest: {lowest['season_label']} "
                f"({lowest['goals_per_match']:.2f})."
            )

    # CHART 2: Match outcome distribution
    with right:
        section_heading(
            "WHO WINS MORE OFTEN?",
            "How completed matches end: home win, draw or away win.",
        )

        outcomes = pd.DataFrame({
            "Match result": [
                "Home team wins",
                "Draw",
                "Away team wins",
            ],
            "Matches": [
                int(metrics["home_wins"]),
                int(metrics["draws"]),
                int(metrics["away_wins"]),
            ],
            "Percentage": [
                float(metrics["home_win_pct"] or 0),
                float(metrics["draw_pct"] or 0),
                float(metrics["away_win_pct"] or 0),
            ],
        })

        fig = px.bar(
            outcomes,
            x="Match result",
            y="Percentage",
            text=outcomes["Percentage"].map(
                lambda x: f"{x:.1f}%"
            ),
            custom_data=["Matches"],
            color="Match result",
            color_discrete_map={
                "Home team wins": "#F04B27",
                "Draw": "#B7D83F",
                "Away team wins": "#3159D9",
            },
        )

        fig.update_traces(
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Share of matches: %{y:.1f}%<br>"
                "Number of matches: %{customdata[0]:,}"
                "<extra></extra>"
            ),
        )

        fig.update_layout(
            showlegend=False,
            xaxis_title="Match result",
            yaxis_title="Share of completed matches (%)",
        )
        fig.update_yaxes(range=[0, 65], ticksuffix="%")

        st.plotly_chart(
            style_plot(fig, 390),
            use_container_width=True,
        )

        if not outcomes.empty and int(metrics["matches"]) > 0:
            most_common = outcomes.loc[
                outcomes["Matches"].idxmax()
            ]

            st.caption(
                f"INSIGHT · Most common result: "
                f"{most_common['Match result']} — "
                f"{int(most_common['Matches']):,} matches "
                f"({most_common['Percentage']:.1f}%)."
            )

    # League standings
    section_heading(
        "LEAGUE TABLE",
        f"Official standings / {season_label} / {league_name}",
    )

    if standings.empty:
        st.warning("No standings records available for this selection.")
    else:
        display = standings.drop(columns=["source"]).copy()

        display.insert(0, "Rank", range(1, len(display) + 1))

        display = display.rename(columns={
            "team": "Team",
            "played": "P",
            "wins": "W",
            "draws": "D",
            "losses": "L",
            "goals_for": "GF",
            "goals_against": "GA",
            "goal_difference": "GD",
            "points": "PTS",
        })

        st.dataframe(
            display,
            hide_index=True,
            use_container_width=True,
            height=420,
            column_config={
                "Rank": st.column_config.NumberColumn(width="small"),
                "Team": st.column_config.TextColumn(width="large"),
                "PTS": st.column_config.NumberColumn(format="%d"),
                "GD": st.column_config.NumberColumn(format="%+d"),
            },
        )

        sources = standings["source"].value_counts(
            dropna=False
        ).to_dict()

        if len(sources) > 1 or any(
            str(k) != "openligadb_api" for k in sources
        ):
            st.caption(f"Standings provenance: {sources}")

    # Recent results
    section_heading(
        "MATCH CENTRE / LATEST RESULTS",
        "Most recently played fixtures in this season.",
    )

    if recent.empty:
        st.info("No completed matches found for this selection.")
    else:
        for start in range(0, len(recent), 3):
            cols = st.columns(3)

            for col, (_, match) in zip(
                cols,
                recent.iloc[start:start + 3].iterrows(),
            ):
                date_label = pd.to_datetime(
                    match["kickoff_utc"]
                ).strftime("%d %b %Y")

                with col:
                    st.markdown(f"""
                    <div class="metric-card"
                         style="min-height:125px;border-left:4px solid #F04B27">
                        <div class="metric-label">
                            MATCHDAY {int(match['matchday'])} · {date_label}
                        </div>
                        <div style="font-weight:700;margin-top:12px">
                            {match['home_team']}
                        </div>
                        <div style="font-family:'Barlow Condensed';
                                    font-size:2rem;font-weight:900;line-height:1.2">
                            {int(match['home_goals'])}
                            <span style="color:#F04B27">:</span>
                            {int(match['away_goals'])}
                        </div>
                        <div style="font-weight:700">
                            {match['away_team']}
                        </div>
                        <div class="metric-foot">{match['result']}</div>
                    </div>
                    """, unsafe_allow_html=True)

    st.markdown("---")
    st.caption(
        "TOUCHLINE//IQ · Figures sourced from PostgreSQL. "
        "Season filters apply to all Overview sections."
    )


if __name__ == "__main__":
    main()











