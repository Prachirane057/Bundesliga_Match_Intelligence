# TOUCHLINE//IQ - Bundesliga Match Intelligence

import sys
from html import escape
from pathlib import Path

import numpy as np
from scipy.stats import poisson

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from sqlalchemy import text
from src.db import engine
from queries import (
    get_filter_options,
    get_club_options,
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
    get_available_matchdays,
    get_time_machine_standings,
    get_points_progression,
    get_matchday_goal_totals,
    get_all_teams,
    get_team_latest_elo,
    get_team_elo_history_all,
    get_team_last_matches,
    get_team_career_wdl,
    get_longest_unbeaten_streak,
    get_league_goal_average,
    get_head_to_head,
    get_simulation_trajectory,
    get_home_advantage_by_season,
    get_covid_home_advantage_comparison,
    get_model_metrics,
    get_model_calibration,
    get_model_prediction_buckets,
    get_model_evaluation_scope,
)

ELO_HOME_BONUS = 60.0
ELO_DRAW_RATE = 0.26379811183732754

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
[data-testid="stHeadingWithActionElements"] h3 {
    color: var(--ink) !important;
    font-family: 'Barlow Condensed', sans-serif !important;
    font-size: 1.65rem !important;
    font-weight: 800 !important;
    letter-spacing: .3px !important;
    text-transform: uppercase !important;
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
    box-sizing: border-box;
    min-width: 0;
    padding: 14px 12px;
    min-height: 112px;
    box-shadow: 0 3px 12px rgba(20,25,20,.025);
}
.metric-label {
    color: #73786F;
    font-size: .64rem;
    font-weight: 800;
    letter-spacing: 1px;
    text-transform: uppercase;
    line-height: 1.35;
}
.metric-value {
    color: #171916;
    font-family: 'Barlow Condensed', sans-serif;
    font-size: clamp(1.7rem, 3vw, 2.45rem);
    font-weight: 800;
    line-height: 1.05;
    margin-top: 6px;
    min-width: 0;
    overflow-wrap: anywhere;
    white-space: normal;
}
.metric-foot {
    color: #858A81;
    font-size: .68rem;
    margin-top: 4px;
    line-height: 1.4;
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
[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] > div,
[data-testid="stSidebar"] [data-testid="stSelectbox"] [role="combobox"] {
    background: #2B3029 !important;
    color: #FFFFFF !important;
    border: 1px solid #697363 !important;
    border-radius: 9px !important;
    box-shadow: none !important;
    -webkit-text-fill-color: #FFFFFF !important;
}
[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] input {
    background: transparent !important;
    color: #FFFFFF !important;
    caret-color: #D8F36A !important;
    -webkit-text-fill-color: #FFFFFF !important;
}
[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] svg {
    fill: #FFFFFF !important;
    color: #FFFFFF !important;
}
[data-baseweb="popover"] [role="listbox"],
[data-baseweb="menu"] {
    background: #252B24 !important;
    border: 1px solid #596154 !important;
}
[data-baseweb="popover"] [role="option"],
[data-baseweb="menu"] [role="option"] {
    background: #252B24 !important;
    color: #FFFFFF !important;
}
[data-baseweb="popover"] [role="option"]:hover,
[data-baseweb="popover"] [aria-selected="true"],
[data-baseweb="menu"] [role="option"]:hover {
    background: #394238 !important;
    color: #D8F36A !important;
}

</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=300, show_spinner=False)
def cached_filter_options():
    return get_filter_options()


@st.cache_data(ttl=300, show_spinner=False)
def cached_club_options(league, season):
    return get_club_options(league, season)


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


@st.cache_data(ttl=300, show_spinner=False)
def cached_available_matchdays(league, season):
    return get_available_matchdays(league, season)


@st.cache_data(ttl=300, show_spinner=False)
def cached_time_machine_standings(league, season, matchday):
    return get_time_machine_standings(league, season, matchday)


@st.cache_data(ttl=300, show_spinner=False)
def cached_points_progression(league, season, matchday=None):
    return get_points_progression(league, season, matchday)


@st.cache_data(ttl=300, show_spinner=False)
def cached_matchday_goal_totals(
    league, season, matchday=None, team_id=None
):
    return get_matchday_goal_totals(league, season, matchday, team_id)


@st.cache_data(ttl=300, show_spinner=False)
def cached_all_teams():
    return get_all_teams()


@st.cache_data(ttl=300, show_spinner=False)
def cached_team_latest_elo(team_id, league=None, season=None, matchday=None):
    return get_team_latest_elo(team_id, league, season, matchday)


@st.cache_data(ttl=300, show_spinner=False)
def cached_team_elo_history_all(team_id, league=None, season=None, matchday=None):
    return get_team_elo_history_all(team_id, league, season, matchday)


@st.cache_data(ttl=300, show_spinner=False)
def cached_team_last_matches(
    team_id, limit=10, league=None, season=None, matchday=None
):
    return get_team_last_matches(team_id, limit, league, season, matchday)


@st.cache_data(ttl=300, show_spinner=False)
def cached_team_career_wdl(team_id, league=None, season=None, matchday=None):
    return get_team_career_wdl(team_id, league, season, matchday)


@st.cache_data(ttl=300, show_spinner=False)
def cached_longest_unbeaten_streak(
    team_id, league=None, season=None, matchday=None
):
    return get_longest_unbeaten_streak(team_id, league, season, matchday)


@st.cache_data(ttl=300, show_spinner=False)
def cached_league_goal_average(
    league, season=None, matchday=None, team_id=None
):
    return get_league_goal_average(league, season, matchday, team_id)


@st.cache_data(ttl=300, show_spinner=False)
def cached_head_to_head(
    home_team_id, away_team_id, limit=5, league=None, season=None,
    matchday=None,
):
    return get_head_to_head(
        home_team_id, away_team_id, limit, league, season, matchday
    )


@st.cache_data(ttl=300, show_spinner=False)
def cached_simulation_trajectory(league, season, matchday=None):
    return get_simulation_trajectory(league, season, matchday)


@st.cache_data(ttl=300, show_spinner=False)
def cached_home_advantage_seasons(
    league, season=None, matchday=None, team_id=None
):
    return get_home_advantage_by_season(
        league, season, matchday, team_id
    )


@st.cache_data(ttl=300, show_spinner=False)
def cached_covid_comparison(league, matchday=None, team_id=None):
    return get_covid_home_advantage_comparison(
        league, matchday, team_id
    )


@st.cache_data(ttl=300, show_spinner=False)
def cached_model_metrics(league=None, season=None, matchday=None, team_id=None):
    return get_model_metrics(league, season, matchday, team_id)


@st.cache_data(ttl=300, show_spinner=False)
def cached_model_calibration(
    league=None, season=None, matchday=None, team_id=None
):
    return get_model_calibration(
        league=league, season=season, matchday=matchday, team_id=team_id
    )


@st.cache_data(ttl=300, show_spinner=False)
def cached_model_prediction_buckets(
    league=None, season=None, matchday=None, team_id=None
):
    return get_model_prediction_buckets(league, season, matchday, team_id)


@st.cache_data(ttl=300, show_spinner=False)
def cached_model_scope():
    return get_model_evaluation_scope()


def elo_match_probabilities(
    rating_home, rating_away,
    home_bonus=ELO_HOME_BONUS, draw_rate=ELO_DRAW_RATE,
):
    expected = 1.0 / (
        1.0 + 10.0 ** (-((rating_home + home_bonus) - rating_away) / 400.0)
    )
    return (
        (1.0 - draw_rate) * expected,
        draw_rate,
        (1.0 - draw_rate) * (1.0 - expected),
    )


def poisson_scoreline_matrix(lam_home, lam_away, max_goals=8):
    goals = np.arange(max_goals + 1)
    return np.outer(poisson.pmf(goals, lam_home), poisson.pmf(goals, lam_away))


def fit_scoreline_lambdas(p_home, p_draw, total_goals):
    best_error = None
    best_split = 0.55
    for split in np.linspace(0.30, 0.70, 81):
        matrix = poisson_scoreline_matrix(
            total_goals * split, total_goals * (1.0 - split)
        )
        error = (
            (np.tril(matrix, -1).sum() - p_home) ** 2
            + (np.trace(matrix) - p_draw) ** 2
        )
        if best_error is None or error < best_error:
            best_error = error
            best_split = split
    return total_goals * best_split, total_goals * (1.0 - best_split)


def metric_card(label, value, foot, accent):
    st.markdown(f"""
    <div class="metric-card" style="border-top:4px solid {escape(str(accent))}">
        <div class="metric-label">{escape(str(label))}</div>
        <div class="metric-value">{escape(str(value))}</div>
        <div class="metric-foot">{escape(str(foot))}</div>
    </div>
    """, unsafe_allow_html=True)


def section_heading(title, subtitle=""):
    st.markdown(f"""
    <div class="section-head">{title}</div>
    <div class="section-sub">{subtitle}</div>
    """, unsafe_allow_html=True)


def page_header(page_name, title_html, subtitle):
    st.markdown(f"""
    <div class="hero">
        <span class="hero-tag">{escape(str(page_name))}</span>
        <h1>{title_html}</h1>
        <p>{escape(str(subtitle))}</p>
    </div>
    """, unsafe_allow_html=True)


def style_plot(fig, height=370, legend_title=None):
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#FFFFFF",
        font=dict(family="DM Sans", color="#30352F", size=12),
        margin=dict(l=70, r=30, t=76, b=68),
        legend=dict(
            orientation="h",
            y=1.16,
            x=0,
            xanchor="left",
            yanchor="bottom",
            bgcolor="rgba(255,255,255,0)",
            borderwidth=0,
            font=dict(color="#30352F", size=11),
            title=dict(
                text=str(legend_title) if legend_title else "",
                font=dict(color="#171916", size=11),
                side="top",
            ),
        ),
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
def cached_team_performance(league, season, matchday=None):
    from queries import get_team_performance
    return get_team_performance(league, season, matchday)


@st.cache_data(ttl=300, show_spinner=False)
def cached_team_home_away(league, season, team_id, matchday=None):
    from queries import get_team_home_away
    return get_team_home_away(league, season, team_id, matchday)


@st.cache_data(ttl=300, show_spinner=False)
def cached_team_progress(league, season, team_id, matchday=None):
    from queries import get_team_matchday_progress
    return get_team_matchday_progress(league, season, team_id, matchday)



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
def cached_season_simulation(league, season, matchday=None):
    return get_season_simulation(league, season, matchday)


def render_probability_trajectory(
    trajectory, column, axis_label, title, subtitle, top_n=8
):
    section_heading(title, subtitle)

    if trajectory.empty:
        st.caption("No simulation trajectory available.")
        return

    df = trajectory.copy()
    df[column] = pd.to_numeric(df[column], errors="coerce")
    label_column = "team_label" if "team_label" in df.columns else "team_name"
    last_matchday = df["as_of_matchday"].max()
    latest_leaders = (
        df[df["as_of_matchday"] == last_matchday]
        .nlargest(top_n, column)[label_column]
        .tolist()
    )
    peak_leaders = (
        df.groupby(label_column)[column]
        .max()
        .nlargest(top_n)
        .index
        .tolist()
    )
    selected_teams = list(dict.fromkeys(latest_leaders + peak_leaders))
    subset = df[df[label_column].isin(selected_teams)].sort_values(
        [label_column, "as_of_matchday"]
    )

    fig = px.line(
        subset,
        x="as_of_matchday",
        y=column,
        color=label_column,
        markers=True,
        labels={
            "as_of_matchday": "Matchday (simulation snapshot)",
            column: axis_label,
            label_column: "Team · League · Season",
        },
    )
    fig.update_traces(line=dict(width=2.5), marker=dict(size=8))
    fig.update_xaxes(dtick=1)
    fig.update_yaxes(ticksuffix="%", rangemode="tozero")
    st.plotly_chart(style_plot(fig, 380, legend_title="Team"), width="stretch")


def render_title_relegation_race(
    league, season, league_name, season_label, matchday=None, team_id=None
):
    page_header(
        "MONTE CARLO MODEL",
        "TITLE &amp; RELEGATION RACE",
        f"{league_name} · {season_label} · Probabilistic season outcome projections",
    )

    snapshots = cached_simulation_snapshots(league, season)

    if snapshots.empty:
        st.warning("No simulation snapshots are available for this league and season.")
        return

    data = cached_season_simulation(
        league, season, matchday
    )
    if team_id is not None and not data.empty:
        data = data[data["team_id"] == team_id].copy()

    if data.empty:
        if matchday is not None:
            first_snapshot = int(snapshots["as_of_matchday"].min())
            st.info(
                f"No stored simulation is available at or before matchday "
                f"{matchday}. The earliest stored snapshot is matchday "
                f"{first_snapshot}."
            )
        else:
            st.warning("No team-level simulation results were found.")
        return

    data = data.copy()

    numeric_columns = [
        "expected_points",
        "p_title",
        "p_relegation",
        "n_sims"
    ]

    for column in numeric_columns:
        data[column] = pd.to_numeric(data[column], errors="coerce")

    data = data.dropna(
        subset=["expected_points", "p_title", "p_relegation"]
    )

    if data.empty:
        st.warning("Simulation results contain no usable probability values.")
        return

    data["title_pct"] = data["p_title"] * 100
    data["top4_pct"] = data["p_top4"] * 100
    data["relegation_pct"] = data["p_relegation"] * 100
    data["display_team"] = data["scenario_label"]

    title_leader = data.loc[data["p_title"].idxmax()]
    combined_scope = league is None or season is None
    top4_scope = (
        data["p_top4"].notna()
        if combined_scope
        else (data["league_shortcut"] == "bl1") & data["p_top4"].notna()
    )
    top4_data = data[top4_scope]
    top4_leader = (
        top4_data.loc[top4_data["p_top4"].idxmax()]
        if not top4_data.empty else None
    )
    relegation_leader = data.loc[data["p_relegation"].idxmax()]
    points_leader = data.loc[data["expected_points"].idxmax()]

    scenario_count = (
        int(
            data[
                "club_scenario_count" if team_id is not None
                else "scenario_count"
            ].max()
        )
        if "scenario_count" in data.columns
        else data[["league_shortcut", "season_start_year"]]
        .drop_duplicates().shape[0]
    )
    snapshot_days = (
        sorted(data["as_of_matchday"].astype(int).unique())
        if not combined_scope else []
    )
    snapshot_round_count = (
        int(data["snapshot_round_count"].max())
        if "snapshot_round_count" in data.columns
        else data["as_of_matchday"].nunique()
    )
    simulation_summary = (
        f"{int(data['n_sims'].sum()):,} club-scenario simulation runs pooled"
        if combined_scope
        else f"{int(data['n_sims'].min()):,} Monte Carlo simulations per scenario"
    )
    record_label = (
        "club records" if combined_scope else "club-season records"
    )
    snapshot_label = (
        "POOLED COMPETITION SNAPSHOTS"
        if combined_scope
        else (
            f"AFTER MATCHDAY {snapshot_days[0]}"
            if len(snapshot_days) == 1
            else "MULTIPLE LEAGUE-SEASON SNAPSHOTS"
        )
    )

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
                {snapshot_label}
            </div>
            <div style="font-size:12px;color:#C5C9C0;margin-top:5px;">
                {simulation_summary}
                · {scenario_count:,} league-season scenario(s)
                · {snapshot_round_count} snapshot round(s) represented
                · {len(data)} {record_label}
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )
    if combined_scope:
        st.caption(
            "SNAPSHOT SCOPE · Each league-season contributes its latest "
            "stored simulation at or before the selected matchday; "
            "probabilities are pooled using each scenario's simulation count."
        )
    else:
        st.caption(
            "SNAPSHOT SCOPE · Each league-season uses its latest stored "
            "simulation "
            + (
                f"at or before matchday {matchday}. "
                if matchday is not None
                else "available for that scenario. "
            )
            + f"Snapshot rounds used: {', '.join(map(str, snapshot_days))}."
        )

    c1, c2, c3, c4 = st.columns(4)

    with c1:
        metric_card(
            "TITLE FAVOURITE",
            title_leader["display_team"],
            f'{title_leader["title_pct"]:.1f}% chance to win the title',
            "#F04B27",
        )

    with c2:
        metric_card(
            "TOP 4 FAVOURITE",
            top4_leader["display_team"] if top4_leader is not None else "N/A",
            (
                f'{top4_leader["top4_pct"]:.1f}% chance to finish in the top four'
                if top4_leader is not None
                else "No Bundesliga 1 simulation in this scope"
            ),
            "#3159D9",
        )

    with c3:
        metric_card(
            "RELEGATION RISK",
            relegation_leader["display_team"],
            f'{relegation_leader["relegation_pct"]:.1f}% relegation chance',
            "#F04B27",
        )

    with c4:
        metric_card(
            "PROJECTED POINTS LEADER",
            points_leader["display_team"],
            f'{points_leader["expected_points"]:.1f} expected points',
            "#237A4B",
        )

    st.divider()

    trajectory = cached_simulation_trajectory(league, season, matchday).copy()
    if team_id is not None and not trajectory.empty:
        trajectory = trajectory[trajectory["team_id"] == team_id].copy()
    for source_col, target_col in [
        ("p_title", "title_pct"),
        ("p_top4", "top4_pct"),
        ("p_relegation", "relegation_pct"),
    ]:
        trajectory[source_col] = pd.to_numeric(
            trajectory[source_col], errors="coerce"
        )
        trajectory[target_col] = trajectory[source_col] * 100

    render_probability_trajectory(
        trajectory, "title_pct", "Title probability (%)",
        "TITLE PROBABILITY LINE CHART",
        "Championship probability across simulation matchdays for the leading contenders.",
    )
    top4_trajectory = trajectory
    if league is None:
        top4_trajectory = cached_simulation_trajectory(
            "bl1", season, matchday
        ).copy()
    elif league == "bl2":
        top4_trajectory = pd.DataFrame()
    if not top4_trajectory.empty:
        top4_trajectory["top4_pct"] = pd.to_numeric(
            top4_trajectory["p_top4"], errors="coerce"
        ) * 100
    if team_id is not None and not top4_trajectory.empty:
        top4_trajectory = top4_trajectory[
            top4_trajectory["team_id"] == team_id
        ].copy()

    render_probability_trajectory(
        top4_trajectory,
        "top4_pct", "Top 4 probability (%)",
        "TOP 4 PROBABILITY LINE CHART",
        (
            "Probability of a top-four finish across BL1 simulation matchdays."
            if league != "bl2"
            else "Top-four is not applicable to 2. Bundesliga snapshots."
        ),
    )
    render_probability_trajectory(
        trajectory, "relegation_pct", "Relegation probability (%)",
        "RELEGATION PROBABILITY LINE CHART",
        "Probability of finishing in the bottom three across simulation matchdays.",
    )

    left, right = st.columns(2)

    with left:
        section_heading(
            "TITLE CONTENDERS",
            "Probability of finishing as league champion",
        )

        title_chart = data.sort_values("title_pct")

        fig_title = go.Figure(go.Bar(
            x=title_chart["title_pct"],
            y=title_chart["display_team"],
            orientation="h",
            name="Title probability (%)",
            marker=dict(color="#F04B27"),
            text=title_chart["title_pct"].map(lambda v: f"{v:.1f}%"),
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "<b>%{y}</b><br>Title chance: %{x:.1f}%<extra></extra>"
            ),
        ))
        fig_title.update_layout(
            xaxis_title="Title Probability (%)",
            yaxis_title="",
            margin=dict(l=10, r=55, t=16, b=60),
        )
        fig_title.update_xaxes(tickformat=",.0f", ticksuffix="%", range=[0, 105])
        st.plotly_chart(
            style_plot(
                fig_title, max(420, 25 * len(title_chart)),
                legend_title="Legend",
            ),
            width="stretch",
        )

    with right:
        section_heading(
            "TOP FOUR PROJECTION",
            "Probability of securing a top-four finish",
        )

        top4_chart = top4_data.sort_values("top4_pct")

        fig_top4 = go.Figure(go.Bar(
            x=top4_chart["top4_pct"],
            y=top4_chart["display_team"],
            orientation="h",
            name="Top 4 probability (%)",
            marker=dict(color="#3159D9"),
            text=top4_chart["top4_pct"].map(lambda v: f"{v:.1f}%"),
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "<b>%{y}</b><br>Top four chance: %{x:.1f}%<extra></extra>"
            ),
        ))
        fig_top4.update_layout(
            xaxis_title="Top Four Probability (%)",
            yaxis_title="",
            margin=dict(l=10, r=55, t=16, b=60),
        )
        fig_top4.update_xaxes(tickformat=",.0f", ticksuffix="%", range=[0, 115])
        st.plotly_chart(
            style_plot(
                fig_top4, max(420, 25 * len(top4_chart)),
                legend_title="Legend",
            ),
            width="stretch",
        )

    st.divider()

    left, right = st.columns(2)

    with left:
        section_heading(
            "RELEGATION WATCH",
            "Clubs with the highest projected relegation probability",
        )

        risk_chart = data.sort_values("relegation_pct")

        fig_risk = go.Figure(go.Bar(
            x=risk_chart["relegation_pct"],
            y=risk_chart["display_team"],
            orientation="h",
            name="Relegation probability (%)",
            marker=dict(color="#F04B27"),
            text=risk_chart["relegation_pct"].map(lambda v: f"{v:.1f}%"),
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "<b>%{y}</b><br>Relegation chance: %{x:.1f}%<extra></extra>"
            ),
        ))
        fig_risk.update_layout(
            xaxis_title="Relegation Probability (%)",
            yaxis_title="",
            margin=dict(l=10, r=55, t=16, b=60),
        )
        fig_risk.update_xaxes(tickformat=",.0f", ticksuffix="%", range=[0, 115])
        st.plotly_chart(
            style_plot(
                fig_risk, max(420, 25 * len(risk_chart)),
                legend_title="Legend",
            ),
            width="stretch",
        )

    with right:
        section_heading(
            "PROJECTED FINAL POINTS",
            "Average expected points at the end of the season",
        )

        points_chart = data.sort_values("expected_points")

        fig_points = go.Figure(go.Bar(
            x=points_chart["expected_points"],
            y=points_chart["display_team"],
            orientation="h",
            name="Expected final points",
            marker=dict(color="#237A4B"),
            text=points_chart["expected_points"].map(lambda v: f"{v:.1f}"),
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "<b>%{y}</b><br>Expected final points: %{x:.1f}<extra></extra>"
            ),
        ))
        max_points = float(points_chart["expected_points"].max())
        fig_points.update_layout(
            xaxis_title="Expected Final Points",
            yaxis_title="",
            margin=dict(l=10, r=55, t=16, b=60),
        )
        fig_points.update_xaxes(tickformat=",.1f", range=[0, max_points * 1.15])
        st.plotly_chart(
            style_plot(
                fig_points, max(420, 25 * len(points_chart)),
                legend_title="Legend",
            ),
            width="stretch",
        )

    st.divider()

    section_heading(
        "COMPLETE SIMULATION TABLE",
        "All clubs ranked by projected title probability at the selected snapshot.",
    )

    display = data.sort_values(
        ["p_title", "expected_points"],
        ascending=[False, False]
    )[
        [
            "scenario_label",
            "as_of_matchday",
            "expected_points",
            "title_pct",
            "top4_pct",
            "relegation_pct",
            "n_sims"
        ]
    ].copy()

    display.columns = [
        "Club · League · Season",
        "Snapshot Matchday",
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
        hide_index=True,
        column_config={
            "Club · League · Season": st.column_config.TextColumn(width="large"),
            "Snapshot Matchday": st.column_config.NumberColumn(format="localized"),
            "Expected Final Points": st.column_config.NumberColumn(
                format="%.2f"
            ),
            "Title Chance (%)": st.column_config.NumberColumn(
                format="%.1f%%"
            ),
            "Top 4 Chance (%)": st.column_config.NumberColumn(
                format="%.1f%%"
            ),
            "Relegation Chance (%)": st.column_config.NumberColumn(
                format="%.1f%%"
            ),
            "Simulations": st.column_config.NumberColumn(
                format="localized"
            ),
        },
    )

    st.divider()

    section_heading("HOW THE MODEL WORKS")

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
def cached_goal_overview(league, season, matchday=None, team_id=None):
    return get_goal_overview(league, season, matchday, team_id)


@st.cache_data(ttl=300, show_spinner=False)
def cached_goal_timing(league, season, matchday=None, team_id=None):
    return get_goal_timing(league, season, matchday, team_id)


@st.cache_data(ttl=300, show_spinner=False)
def cached_top_scorers(league, season, matchday=None, team_id=None):
    return get_top_scorers(league, season, matchday, team_id)


@st.cache_data(ttl=300, show_spinner=False)
def cached_team_goal_stats(league, season, matchday=None, team_id=None):
    return get_team_goal_stats(league, season, matchday, team_id)


@st.cache_data(ttl=300, show_spinner=False)
def cached_goal_records(league, season, matchday=None, team_id=None):
    return get_goal_records(league, season, matchday, team_id)


def render_goal_intelligence(
    league, season, league_name, season_label, matchday=None, team_id=None
):
    page_header(
        "GOAL INTELLIGENCE / SCORING ANALYTICS",
        "THE STORY<br>IN EVERY GOAL.",
        f"{league_name} · {season_label} · Scoring patterns, players and clubs.",
    )

    overview = cached_goal_overview(league, season, matchday, team_id)

    if overview.empty:
        st.warning("No goal overview data is available for this selection.")
        return

    summary = overview.iloc[0]
    total_goals = int(summary["total_goals"] or 0)
    matches = int(summary["matches"] or 0)
    recorded_goal_events = int(summary["recorded_goal_events"] or 0)
    home_goals = int(summary["home_goals"] or 0)
    away_goals = int(summary["away_goals"] or 0)
    unassigned_team_events = int(summary["unassigned_goal_events"] or 0)

    if matches == 0:
        st.info("No completed, scored matches are available for this selection.")
        return

    c1, c2, c3, c4 = st.columns(4)
    goal_cards = [
        ("TOTAL GOALS", f"{total_goals:,}", "From final scorelines", "#F04B27"),
        (
            "GOALS PER MATCH",
            f'{float(summary["goals_per_match"] or 0):.2f}',
            "Scoreboard goals per match",
            "#3159D9",
        ),
        ("MATCHES ANALYSED", f"{matches:,}", "Completed fixtures", "#237A4B"),
        (
            "RECORDED PENALTY GOALS",
            f'{int(summary["penalty_goals"] or 0):,}',
            "Available goal-event data",
            "#B0CF36",
        ),
    ]
    for column, card in zip([c1, c2, c3, c4], goal_cards):
        with column:
            metric_card(*card)

    st.caption(
        f"Scoreboard totals are authoritative. The source has "
        f"{recorded_goal_events:,} recorded goal events; event counts differ "
        f"from scorelines in "
        f'{int(summary["event_mismatch_matches"] or 0):,} completed matches. '
        "Timing, scorer and event-flag analyses use only recorded goal events."
    )

    st.subheader("SCOREBOARD AND GOAL-EVENT BREAKDOWN")
    b1, b2, b3, b4 = st.columns(4)
    event_cards = [
        ("HOME GOALS", f"{home_goals:,}", "From final scorelines", "#F04B27"),
        ("AWAY GOALS", f"{away_goals:,}", "From final scorelines", "#3159D9"),
        (
            "RECORDED OWN GOALS",
            f'{int(summary["own_goals"] or 0):,}',
            "Available goal-event data",
            "#237A4B",
        ),
        (
            "API OVERTIME FLAGS",
            f'{int(summary["source_flagged_goals"] or 0):,}',
            "Available goal-event data",
            "#B0CF36",
        ),
    ]
    for column, card in zip([b1, b2, b3, b4], event_cards):
        with column:
            metric_card(*card)

    if unassigned_team_events > 0:
        st.caption(
            f"{unassigned_team_events:,} recorded goal events have no valid "
            "home/away scoring-team ID."
        )

    st.divider()

    left, right = st.columns(2)

    with left:
        st.subheader("WHEN GOALS HAPPEN")
        st.caption(
            "Recorded goal events by 15-minute interval; source coverage "
            "is incomplete for some matches."
        )

        timing = cached_goal_timing(league, season, matchday, team_id)
        if timing.empty:
            st.info("Goal timing data is unavailable.")
        else:
            unknown_minutes = int(
                timing.loc[timing["time_period"] == "Unknown", "goals"].sum()
            )
            if unknown_minutes > 0:
                st.caption(
                    f"{unknown_minutes:,} goal events with unknown minutes "
                    "are excluded from the timing and half-time charts."
                )
            timing = timing[timing["time_period"] != "Unknown"].copy()
            fig_timing = px.bar(
                timing,
                x="time_period",
                y="goals",
                text="goals",
                color="goals",
                color_continuous_scale=["#B7C9BE", "#174B38", "#F04B27"]
            )
            fig_timing.update_traces(
                texttemplate="%{text:,.0f}",
                textposition="outside",
                cliponaxis=False,
            )
            style_plot(fig_timing, 370)
            fig_timing.update_layout(
                height=370,
                showlegend=False,
                coloraxis_showscale=False,
                xaxis_title="Match Minute",
                yaxis_title="Goals",
                margin=dict(l=10, r=15, t=15, b=10)
            )
            fig_timing.update_yaxes(tickformat=",.0f")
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
        style_plot(fig_half, 370)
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
        st.caption(
            "Leading recorded scorer events; source event coverage is incomplete "
            "for some matches."
        )

        scorers = cached_top_scorers(league, season, matchday, team_id)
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
                cliponaxis=False,
                texttemplate="%{text:,.0f}",
                hovertemplate=(
                    "<b>%{y}</b><br>Club: %{customdata[0]}<br>"
                    "Goals: %{x:,.0f}<br>"
                    "Penalty goals: %{customdata[1]:,.0f}<extra></extra>"
                ),
            )
            style_plot(fig_scorers, 430)
            fig_scorers.update_layout(
                height=430,
                showlegend=False,
                coloraxis_showscale=False,
                xaxis_title="Goals",
                yaxis_title="",
                margin=dict(l=10, r=35, t=15, b=10)
            )
            fig_scorers.update_xaxes(tickformat=",.0f")
            st.plotly_chart(fig_scorers, width="stretch")

    with right:
        st.subheader("CLUB SCORING POWER")
        st.caption("Goals scored versus goals conceded")

        team_stats = cached_team_goal_stats(
            league, season, matchday, team_id
        )
        if team_stats.empty:
            st.info("Team scoring statistics are unavailable.")
        else:
            fig_teams = px.scatter(
                team_stats,
                x="goals_scored",
                y="goals_conceded",
                size="matches_played",
                size_max=10,
                hover_name="team_name",
                hover_data={
                    "scoring_rate": ":.2f",
                    "goals_scored": ":,.0f",
                    "goals_conceded": ":,.0f",
                    "matches_played": ":,.0f",
                },
                labels={
                    "goals_scored": "Goals Scored",
                    "goals_conceded": "Goals Conceded"
                }
            )
            fig_teams.update_traces(
                marker=dict(
                    color="#F04B27",
                    line=dict(width=0.7, color="#20251F")
                )
            )
            style_plot(fig_teams, 430)
            fig_teams.update_layout(
                height=430,
                margin=dict(l=10, r=10, t=15, b=10)
            )
            fig_teams.update_xaxes(tickformat=",.0f")
            fig_teams.update_yaxes(tickformat=",.0f")
            st.plotly_chart(fig_teams, width="stretch")

    st.divider()

    st.subheader("CLUB GOAL LEADERBOARD")
    st.caption("Season scoring and defensive record for every club")

    team_stats = cached_team_goal_stats(league, season, matchday, team_id)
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
            hide_index=True,
            column_config={
                "Club": st.column_config.TextColumn(width="medium"),
                "Goals Scored": st.column_config.NumberColumn(
                    format="localized"
                ),
                "Goals Conceded": st.column_config.NumberColumn(
                    format="localized"
                ),
                "Matches Played": st.column_config.NumberColumn(
                    format="localized"
                ),
                "Goals per Match": st.column_config.NumberColumn(
                    format="%.2f"
                ),
            },
        )

    st.divider()

    st.subheader("COMPLETE GOAL RECORDS")
    st.caption("Recorded goal events in the selected league and season")

    records = cached_goal_records(league, season, matchday, team_id)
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
            "is_overtime": "API Overtime Flag"
        })
        st.dataframe(
            display,
            width="stretch",
            hide_index=True,
            column_config={
                "Matchday": st.column_config.NumberColumn(format="localized"),
                "Match Date": st.column_config.TextColumn(width="small"),
                "Minute": st.column_config.NumberColumn(format="localized"),
                "Home FT": st.column_config.NumberColumn(format="localized"),
                "Away FT": st.column_config.NumberColumn(format="localized"),
                "Home Score After": st.column_config.NumberColumn(
                    format="localized"
                ),
                "Away Score After": st.column_config.NumberColumn(
                    format="localized"
                ),
                "Penalty": st.column_config.CheckboxColumn(),
                "Own Goal": st.column_config.CheckboxColumn(),
                "API Overtime Flag": st.column_config.CheckboxColumn(),
            },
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

    elo_cards = [
        ("TOP RATED CLUB", top_team["short_name"], "Highest current rating", "#F04B27"),
        ("HIGHEST ELO", f'{top_team["elo_rating"]:.2f}', "Top club rating", "#3159D9"),
        ("AVERAGE ELO", f"{average_elo:.2f}", "Mean across ranked clubs", "#237A4B"),
        ("RANKED CLUBS", f"{len(rankings):,}", "Clubs with a current rating", "#B0CF36"),
    ]
    for column, card in zip([col1, col2, col3, col4], elo_cards):
        with column:
            metric_card(*card)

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
            texttemplate="%{text:,.1f}",
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "<b>%{y}</b><br>Elo rating: %{x:,.2f}<extra></extra>"
            ),
        )

        style_plot(fig, 420)
        fig.update_layout(
            height=420,
            showlegend=False,
            coloraxis_showscale=False,
            xaxis_title="Elo Rating",
            yaxis_title="",
            margin=dict(l=10, r=45, t=15, b=10)
        )
        fig.update_xaxes(tickformat=",.1f")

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
                marker=dict(size=6),
                hovertemplate=(
                    "<b>%{x|%d %b %Y}</b><br>"
                    "Matchday: %{customdata[0]}<br>"
                    "Opponent: %{customdata[1]}<br>"
                    "Goals for: %{customdata[2]:,.0f}<br>"
                    "Goals against: %{customdata[3]:,.0f}<br>"
                    "Elo before: %{customdata[4]:,.2f}<br>"
                    "Elo after: %{y:,.2f}<extra></extra>"
                ),
            )

            style_plot(fig_history, 420)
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

            metric_card(
                "SEASON RATING CHANGE",
                f"{rating_change:+.2f}",
                "Latest rating minus season-opening rating",
                "#F04B27",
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
        hide_index=True,
        column_config={
            "Rank": st.column_config.NumberColumn(format="localized"),
            "Club": st.column_config.TextColumn(width="medium"),
            "Elo Rating": st.column_config.NumberColumn(format="%.2f"),
            "Latest Matchday": st.column_config.NumberColumn(
                format="localized"
            ),
            "Latest Match Date": st.column_config.TextColumn(width="small"),
        },
    )

    st.caption(
        "MODEL NOTE / Ratings are sourced from the PostgreSQL elo_rating "
        "table and represent each club's latest completed match in the selected season."
    )

def render_team_profile(
    league, season, league_name, season_label, matchday=None, team_id=None
):
    performance = cached_team_performance(league, season, matchday)
    if team_id is not None:
        performance = performance[
            performance["team_id"] == team_id
        ].copy()

    if performance.empty:
        st.warning("No team performance records are available for this selection.")
        return

    combined_scope = league is None or season is None
    page_header(
        "TEAM PROFILE",
        "EVERY CLUB.<br>EVERY DETAIL.",
        f"{league_name} · {season_label} · Elo strength, home/away splits, "
        "form and consistency.",
    )

    performance = performance.copy()
    performance["scope_points"] = (
        performance["calculated_points"]
        if matchday is not None or combined_scope
        else performance["official_points"]
    )
    performance["display_team"] = (
        performance["team_name"] + " · " + performance["scope_label"]
    )
    team_options = performance["display_team"].tolist()

    selected_option = st.selectbox(
        "SELECT TEAM",
        team_options,
        key=(
            f"team_profile_selected_team_{league}_{season}_"
            f"{matchday}_{team_id}"
        ),
    )
    selected_row = performance[
        performance["display_team"] == selected_option
    ].iloc[0]
    selected_team = selected_row["team_name"]
    selected_league = selected_row["league_shortcut"]
    selected_season = (
        int(selected_row["season_start_year"])
        if pd.notna(selected_row["season_start_year"])
        else None
    )
    team_id = int(selected_row["team_id"])
    latest_elo = cached_team_latest_elo(
        team_id, selected_league, selected_season, matchday
    )
    elo_history = cached_team_elo_history_all(
        team_id, selected_league, selected_season, matchday
    )
    last_matches = cached_team_last_matches(
        team_id, 10, selected_league, selected_season, matchday
    )
    career = cached_team_career_wdl(
        team_id, selected_league, selected_season, matchday
    )
    streak = cached_longest_unbeaten_streak(
        team_id, selected_league, selected_season, matchday
    )
    home_away = cached_team_home_away(
        selected_league, selected_season, team_id, matchday
    )
    progress = cached_team_progress(
        selected_league, selected_season, team_id, matchday
    )

    section_heading(
        f"{selected_team.upper()} / PERFORMANCE SNAPSHOT",
        f"{selected_row['scope_label']} · "
        + (
            f"Through matchday {matchday}"
            if matchday is not None
            else (
                "Combined completed matches across selected seasons"
                if combined_scope else "Full-season results"
            )
        ) + ".",
    )

    k1, k2, k3, k4, k5, k6 = st.columns(6)

    point_value = (
        selected_row["calculated_points"]
        if matchday is not None or combined_scope
        else selected_row["official_points"]
    )
    point_foot = (
        f"Calculated through matchday {matchday}"
        if matchday is not None
        else (
            "Calculated across selected seasons"
            if combined_scope else "Official full-season table points"
        )
    )
    cards = [
        ("POINTS", int(point_value), point_foot, "#F04B27"),
        ("WINS", int(selected_row["wins"]), "Matches won in this scope", "#3159D9"),
        ("GOALS FOR", int(selected_row["goals_for"]), "Goals scored in this scope", "#237A4B"),
        ("GOALS AGAINST", int(selected_row["goals_against"]), "Goals conceded in this scope", "#B0CF36"),
        ("GOAL DIFFERENCE", f"{int(selected_row['goal_difference']):+d}", "Scored minus conceded", "#F04B27"),
        ("MATCHES", int(selected_row["played"]), "Completed fixtures in this scope", "#3159D9"),
    ]

    for col, card in zip([k1, k2, k3, k4, k5, k6], cards):
        with col:
            metric_card(*card)

    latest_row = latest_elo.iloc[0] if not latest_elo.empty else None
    elo_value = (
        f"{float(latest_row['rating_after']):.1f}"
        if latest_row is not None else "—"
    )
    elo_date = (
        pd.to_datetime(latest_row["kickoff_utc"]).strftime("%d %b %Y")
        if latest_row is not None else "—"
    )
    elo_scope_foot = (
        f"{selected_row['scope_label']}"
        + (
            f" · through matchday {matchday}"
            if matchday is not None else " · latest in scope"
        )
    )
    streak_value = int(streak["longest_unbeaten"] or 0)
    streak_foot = (
        f"{int(streak['streak_wins'] or 0)}W / "
        f"{int(streak['streak_draws'] or 0)}D in longest run"
    )
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        metric_card(
            "CURRENT ELO RATING",
            elo_value,
            elo_scope_foot,
            "#D8F36A",
        )
    with c2:
        metric_card(
            "LATEST RATING DATE",
            elo_date,
            elo_scope_foot,
            "#3159D9",
        )
    with c3:
        metric_card(
            "MATCHES IN SCOPE",
            f"{int(career['played']):,}",
            f"{selected_row['scope_label']} · completed matches",
            "#3159D9",
        )
    with c4:
        metric_card("LONGEST UNBEATEN", streak_value, streak_foot, "#237A4B")
    with c5:
        metric_card(
            "SCOPE W / D / L",
            f"{int(selected_row['wins'])}W / "
            f"{int(selected_row['draws'])}D / "
            f"{int(selected_row['losses'])}L",
            f"{selected_row['scope_label']}",
            "#F04B27",
        )

    st.markdown("")
    section_heading(
        "ELO RATING HISTORY",
        f"Match-by-match rating in {selected_row['scope_label']}"
        + (
            f" through matchday {matchday}. Baseline = 1500."
            if matchday is not None else ". Baseline = 1500."
        ),
    )

    if elo_history.empty:
        st.info("No Elo history available for this team.")
    else:
        history = elo_history.copy()
        history["season_label"] = history["season_start_year"].apply(
            lambda x: f"{int(x)}/{str(int(x) + 1)[-2:]}"
        )
        elo_fig = go.Figure()
        elo_fig.add_trace(go.Scatter(
            x=history["kickoff_utc"],
            y=history["rating_after"],
            mode="lines",
            line=dict(color="#F04B27", width=2.5),
            name="Elo rating",
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Elo: %{y:.1f}<br>"
                "<extra></extra>"
            ),
        ))
        season_end = (
            history.groupby("season_start_year", as_index=False)
            .last()[["season_start_year", "kickoff_utc", "rating_after", "season_label"]]
        )
        elo_fig.add_trace(go.Scatter(
            x=season_end["kickoff_utc"],
            y=season_end["rating_after"],
            mode="markers",
            marker=dict(size=8, color="#D8F36A", line=dict(color="#20251F", width=1)),
            name="Season end",
            customdata=season_end["season_label"],
            hovertemplate=(
                "<b>End of %{customdata[0]}</b><br>"
                "Elo: %{y:.1f}<extra></extra>"
            ),
        ))
        elo_fig.add_hline(
            y=1500, line_dash="dash", line_color="#777C73",
            annotation_text="1500 baseline",
            annotation_position="bottom right",
        )
        elo_fig.update_layout(
            xaxis_title="Date",
            yaxis_title="Elo rating",
            hovermode="x unified",
        )
        elo_fig.update_yaxes(rangemode="tozero")
        st.plotly_chart(
            style_plot(elo_fig, 400, legend_title="Series"),
            width="stretch",
        )
        peak = history.loc[history["rating_after"].idxmax()]
        st.caption(
            f"INSIGHT · Peak Elo: {float(peak['rating_after']):.1f} "
            f"on {pd.to_datetime(peak['kickoff_utc']).strftime('%d %b %Y')} "
            f"· Current: {elo_value}."
        )

    section_heading(
        "HOME VS AWAY POINTS",
        f"Points earned at home compared with away across {league_name} · {season_label}.",
    )

    if home_away.empty:
        st.caption("No home/away fixture data for this team in the selected season.")
    else:
        venue_points = home_away[["venue", "points", "wins", "draws", "losses"]].copy()
        venue_points["venue"] = venue_points["venue"].map(
            {"Home": "Home", "Away": "Away"}
        )
        points_fig = px.bar(
            venue_points,
            x="venue",
            y="points",
            color="venue",
            text="points",
            color_discrete_map={"Home": "#F04B27", "Away": "#3159D9"},
            labels={"venue": "Location", "points": "Points"},
        )
        points_fig.update_traces(textposition="outside", cliponaxis=False)
        points_fig.update_layout(yaxis_title="Points")
        st.plotly_chart(
            style_plot(points_fig, 300, legend_title="Venue"),
            width="stretch",
        )

    section_heading(
        "WIN / DRAW / LOSS STATISTICS",
        "Career results and details of the longest unbeaten run.",
    )

    wdl = pd.DataFrame({
        "Result": ["Wins", "Draws", "Losses"],
        "Matches": [
            int(career["wins"]),
            int(career["draws"]),
            int(career["losses"]),
        ],
    })
    c_left, c_right = st.columns([1, 1.3])
    with c_left:
        wdl_fig = px.bar(
            wdl,
            x="Result",
            y="Matches",
            color="Result",
            text="Matches",
            color_discrete_map={
                "Wins": "#237A4B",
                "Draws": "#B7D83F",
                "Losses": "#F04B27",
            },
        )
        wdl_fig.update_traces(textposition="outside", cliponaxis=False)
        wdl_fig.update_layout(yaxis_title="Matches")
        st.plotly_chart(
            style_plot(wdl_fig, 310, legend_title="Result"),
            width="stretch",
        )
    with c_right:
        section_heading("LONGEST UNBEATEN RUN DETAILS")
        streak_start = pd.to_datetime(streak["streak_start"], errors="coerce")
        streak_end = pd.to_datetime(streak["streak_end"], errors="coerce")
        st.write(
            f"**Run:** {streak_start.strftime('%d %b %Y') if pd.notna(streak_start) else '-'}"
            f" → {streak_end.strftime('%d %b %Y') if pd.notna(streak_end) else '-'}"
        )
        st.write(
            f"**Record in run:** {int(streak['streak_wins'] or 0)} wins, "
            f"{int(streak['streak_draws'] or 0)} draws · "
            f"Career: {int(career['played'])} matches"
        )

    section_heading(
        "LAST 10 MATCHES",
        "Most recent results with venue, opponent and W/D/L outcome.",
    )

    if last_matches.empty:
        st.caption("No recent match results found for this team.")
    else:
        recent_table = last_matches[[
            "kickoff_utc", "league_shortcut", "season_start_year",
            "venue", "opponent", "goals_for", "goals_against", "result",
        ]].copy()
        recent_table["Date"] = pd.to_datetime(
            recent_table["kickoff_utc"]
        ).dt.strftime("%d %b %Y")
        recent_table["Season"] = recent_table["season_start_year"].apply(
            lambda x: f"{int(x)}/{str(int(x) + 1)[-2:]}"
        )
        recent_table["Venue"] = recent_table["venue"].map(
            {"H": "Home", "A": "Away"}
        )
        recent_table["Score"] = (
            recent_table["goals_for"].astype(str)
            + " : "
            + recent_table["goals_against"].astype(str)
        )
        recent_table["Result"] = recent_table["result"].map(
            {"W": "Win", "D": "Draw", "L": "Loss"}
        )
        st.dataframe(
            recent_table[[
                "Date", "Season", "league_shortcut", "Venue",
                "opponent", "Score", "Result",
            ]].rename(columns={
                "league_shortcut": "League",
                "opponent": "Opponent",
            }),
            hide_index=True,
            width="stretch",
        )

    st.markdown("")

    left = st.container()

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
            color="scope_points",
            color_continuous_scale=["#D8F36A", "#F04B27"],
            hover_name="display_team",
            hover_data={
                "played": True,
                "goals_for": True,
                "goals_against": True,
                "scope_points": True,
                "goals_for_per_match": ":.2f",
                "goals_against_per_match": ":.2f",
            },
            labels={
                "goals_for_per_match": "Goals scored per match",
                "goals_against_per_match": "Goals conceded per match",
                "scope_points": (
                    "Points through selected matchday"
                    if matchday is not None else "Official points"
                ),
            },
        )

        scatter.update_traces(
            textposition="top center",
            textfont=dict(size=9),
            marker=dict(size=12, line=dict(width=1, color="#FFFFFF")),
        )
        selected_point = performance[
            performance["display_team"] == selected_option
        ]

        scatter.add_trace(go.Scatter(
            x=selected_point["goals_for_per_match"],
            y=selected_point["goals_against_per_match"],
            mode="markers+text",
            text=selected_point["display_team"],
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

        scatter.data[0].name = "Club (colour = points)"
        scatter.data[0].showlegend = True
        scatter.data[1].showlegend = True
        scatter.update_layout(coloraxis_showscale=False, showlegend=True)

        st.plotly_chart(
            style_plot(scatter, 420, legend_title="Series"),
            width="stretch",
        )

        best_attack = performance.loc[
            performance["goals_for_per_match"].idxmax()
        ]
        best_defence = performance.loc[
            performance["goals_against_per_match"].idxmin()
        ]

        st.caption(
            f"INSIGHT · Best attack: {best_attack['display_team']} "
            f"({best_attack['goals_for_per_match']:.2f}/match). "
            f"Best defence: {best_defence['display_team']} "
            f"({best_defence['goals_against_per_match']:.2f} conceded/match)."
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
            name="Cumulative points",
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
            xaxis_title="Matchday",
            yaxis_title="Cumulative league points",
        )
        progress_fig.update_xaxes(dtick=2)
        progress_fig.update_yaxes(
            rangemode="tozero",
            nticks=8,
            tickformat=",.0f",
        )

        st.plotly_chart(
            style_plot(progress_fig, 390, legend_title="Series"),
            width="stretch",
        )

        st.caption(
            f"INSIGHT · {selected_team} earned "
            f"{int(progress['cumulative_points'].iloc[-1])} points "
            f"across {len(progress)} matchdays with recorded results."
        )

    st.markdown("")
    section_heading(
        "THE LEAGUE FIELD",
        (
            "Compare calculated points through the selected matchday."
            if matchday is not None
            else "Compare official points within each selected league-season."
        ),
    )

    comparison_default = performance["display_team"].head(5).tolist()
    comparison_teams = st.multiselect(
        "COMPARE TEAMS",
        options=performance["display_team"].tolist(),
        default=comparison_default,
        key=f"team_profile_comparison_{league}_{season}_{matchday}",
    )

    if comparison_teams:
        comparison = performance[
            performance["display_team"].isin(comparison_teams)
        ].sort_values("scope_points", ascending=True)

        comparison_fig = go.Figure(go.Bar(
            x=comparison["scope_points"],
            y=comparison["display_team"],
            orientation="h",
            name=(
                "Calculated points through selected matchday"
                if matchday is not None else "Official points"
            ),
            marker=dict(color="#F04B27"),
            text=comparison["scope_points"].astype(str),
            textposition="outside",
            cliponaxis=False,
            customdata=comparison[["wins", "draws", "losses"]],
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Points: %{x}<br>"
                "Wins: %{customdata[0]}<br>"
                "Draws: %{customdata[1]}<br>"
                "Losses: %{customdata[2]}"
                "<extra></extra>"
            ),
        ))
        max_comp_points = float(comparison["scope_points"].max())
        comparison_fig.update_layout(
            xaxis_title=(
                "Calculated points through selected matchday"
                if matchday is not None else "Official league points"
            ),
            yaxis_title="",
            margin=dict(l=10, r=55, t=16, b=60),
        )
        comparison_fig.update_xaxes(
            rangemode="tozero", range=[0, max_comp_points * 1.15]
        )

        st.plotly_chart(
            style_plot(
                comparison_fig,
                max(370, 48 * len(comparison)),
                legend_title="Legend",
            ),
            width="stretch",
        )
    else:
        st.caption("Select at least one team to display the comparison.")

    st.markdown("")
    section_heading(
        "FULL TEAM PERFORMANCE",
        (
            "Match-derived totals through the selected matchday; official "
            "points remain full-season reference values."
            if matchday is not None
            else "Match-derived statistics alongside official league points."
        ),
    )

    table = performance[[
        "scope_label",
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
        "scope_label": "League and Season",
        "team_name": "Team",
        "played": "Matches Played",
        "wins": "Wins",
        "draws": "Draws",
        "losses": "Losses",
        "goals_for": "Goals Scored",
        "goals_against": "Goals Conceded",
        "goal_difference": "Goal Difference",
        "calculated_points": "Calculated Points",
        "official_points": "Official Full-season Points",
    })
    table = table.sort_values(
        ["Calculated Points", "Goal Difference", "Goals Scored", "Team"],
        ascending=[False, False, False, True],
    )

    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        height=440,
        column_config={
            "Team": st.column_config.TextColumn(width="medium"),
            "League and Season": st.column_config.TextColumn(width="medium"),
            "Matches Played": st.column_config.NumberColumn(format="localized"),
            "Wins": st.column_config.NumberColumn(format="localized"),
            "Draws": st.column_config.NumberColumn(format="localized"),
            "Losses": st.column_config.NumberColumn(format="localized"),
            "Goals Scored": st.column_config.NumberColumn(format="localized"),
            "Goals Conceded": st.column_config.NumberColumn(format="localized"),
            "Goal Difference": st.column_config.NumberColumn(format="%+d"),
            "Calculated Points": st.column_config.NumberColumn(format="localized"),
            "Official Full-season Points": st.column_config.NumberColumn(format="localized"),
        },
    )

    point_mismatches = int(
        (performance["calculated_points"] != performance["official_points"]).sum()
    )
    if matchday is not None:
        st.caption(
            "PARTIAL-SEASON SCOPE · Calculated points reflect finished "
            f"matches through matchday {matchday}; official table points are "
            "full-season values and are shown for reference only."
        )
    elif point_mismatches == 0:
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
        column_config={
            "Kick-off (IST)": st.column_config.TextColumn(width="medium"),
            "Matchday": st.column_config.NumberColumn(format="localized"),
            "Home team": st.column_config.TextColumn(width="medium"),
            "Score": st.column_config.TextColumn(width="small"),
            "Away team": st.column_config.TextColumn(width="medium"),
            "Venue": st.column_config.TextColumn(width="large"),
            "Result": st.column_config.TextColumn(width="small"),
        },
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

    source_flag_mask = timeline["is_overtime"].fillna(False)

    timeline.loc[
        source_flag_mask,
        "Event"
    ] = timeline.loc[
        source_flag_mask,
        "Event"
    ] + " ? API overtime flag"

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
        column_config={
            "Minute": st.column_config.TextColumn(width="small"),
            "Scoring team": st.column_config.TextColumn(width="medium"),
            "Player": st.column_config.TextColumn(width="medium"),
            "Event": st.column_config.TextColumn(width="medium"),
            "Score after event": st.column_config.TextColumn(width="small"),
        },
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


def render_data_health(
    league, season, league_name, season_label, matchday=None
):
    page_header(
        "SYSTEM MONITORING",
        "DATA HEALTH",
        "ETL pipeline run history, data-quality rules and "
        f"official-versus-computed table reconciliation · {league_name} · {season_label}.",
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

    section_heading("SYSTEM HEALTH")

    c1, c2, c3, c4 = st.columns(4)
    health_cards = [
        ("LATEST QUALITY CHECKS", f"{checks:,}", "Rules in the latest run", "#3159D9"),
        ("PASSED CHECKS", f"{passed:,}", "Passed in the latest run", "#237A4B"),
        ("FAILED CHECKS", f"{failed:,}", "Failed in the latest run", "#F04B27"),
        (
            "QUALITY RUNS",
            f'{int(d["total_runs"] or 0):,}',
            "Recorded validation runs",
            "#B0CF36",
        ),
    ]
    for column, card in zip([c1, c2, c3, c4], health_cards):
        with column:
            metric_card(*card)

    if errors > 0:
        st.error(
            f"Data quality alert: {errors} ERROR rule"
            f"{'s' if errors != 1 else ''} failed in the latest run."
        )
    elif warnings > 0:
        st.warning(
            f"{warnings} WARN rule"
            f"{'s' if warnings != 1 else ''} reported issues in the latest run."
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

    section_heading(
        "LATEST VALIDATION RESULTS",
        "Rule-level results from the most recent data quality run.",
    )

    dq_results = cached_latest_dq_results()

    if dq_results.empty:
        st.info("No validation results are available.")
    else:
        dq_display = dq_results.copy()
        dq_display["Result"] = dq_display["passed"].map(
            {True: "PASS", False: "FAIL"}
        )
        dq_display["checked_at"] = pd.to_datetime(
            dq_display["checked_at"], errors="coerce"
        ).dt.strftime("%d %b %Y, %H:%M")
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
            hide_index=True,
            column_config={
                "Validation Rule": st.column_config.TextColumn(width="large"),
                "Database Table": st.column_config.TextColumn(width="medium"),
                "Severity": st.column_config.TextColumn(width="small"),
                "Failed Rows": st.column_config.NumberColumn(
                    format="localized"
                ),
                "Checked At": st.column_config.TextColumn(width="medium"),
                "Result": st.column_config.TextColumn(width="small"),
            },
        )

        severity_counts = (
            dq_results.groupby("severity", dropna=False)
            .size()
            .reset_index(name="checks")
        )

        left, right = st.columns([1, 1.4])

        with left:
            section_heading("CHECKS BY SEVERITY")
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
            fig_severity.update_traces(
                textposition="outside",
                texttemplate="%{text:,.0f}",
            )
            fig_severity.update_layout(
                xaxis_title="Severity",
                yaxis_title="Checks",
            )
            fig_severity.update_yaxes(tickformat=",.0f")
            st.plotly_chart(
                style_plot(fig_severity, 340, legend_title="Severity"),
                width="stretch",
            )

        with right:
            section_heading("VALIDATION INTERPRETATION")
            st.write(
                f"- Failed ERROR rules: **{errors}**"
            )
            st.write(
                f"- Failed WARN rules: **{warnings}**"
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

    section_heading(
        "ETL PIPELINE MONITOR",
        "Execution history, load volumes and pipeline status.",
    )

    e1, e2, e3, e4 = st.columns(4)
    etl_cards = [
        (
            "TOTAL PIPELINE RUNS",
            f'{int(e["total_runs"] or 0):,}',
            "Recorded ETL runs",
            "#3159D9",
        ),
        (
            "SUCCESSFUL RUNS",
            f'{int(e["successful_runs"] or 0):,}',
            "Completed successfully",
            "#237A4B",
        ),
        (
            "UNSUCCESSFUL RUNS",
            f'{int(e["unsuccessful_runs"] or 0):,}',
            "Completed with an issue",
            "#F04B27",
        ),
        (
            "LATEST STATUS",
            str(e["latest_status"] or "N/A").upper(),
            str(e["latest_step"] or "Latest pipeline step"),
            "#B0CF36",
        ),
    ]
    for column, card in zip([e1, e2, e3, e4], etl_cards):
        with column:
            metric_card(*card)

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
        for column in ["started_at", "finished_at"]:
            history_display[column] = pd.to_datetime(
                history_display[column], errors="coerce"
            ).dt.strftime("%d %b %Y, %H:%M")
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
            hide_index=True,
            column_config={
                "Pipeline Step": st.column_config.TextColumn(width="medium"),
                "Status": st.column_config.TextColumn(width="small"),
                "Rows Extracted": st.column_config.NumberColumn(
                    format="localized"
                ),
                "Rows Loaded": st.column_config.NumberColumn(
                    format="localized"
                ),
                "Started At": st.column_config.TextColumn(width="medium"),
                "Finished At": st.column_config.TextColumn(width="medium"),
                "Error": st.column_config.TextColumn(width="large"),
            },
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
            hover_data={
                "status": True,
                "rows_extracted": ":,.0f",
                "rows_loaded": ":,.0f",
            },
            labels={
                "started_at": "Pipeline Run",
                "rows_loaded": "Rows Loaded",
                "pipeline_step": "Pipeline Step"
            }
        )
        style_plot(fig_etl, 390, legend_title="Pipeline Step")
        fig_etl.update_layout(margin=dict(l=70, r=30, t=76, b=95))
        fig_etl.update_yaxes(tickformat=",.0f")
        st.plotly_chart(fig_etl, width="stretch")

    st.divider()

    section_heading(
        "STANDINGS RECONCILIATION",
        f"{league_name} · {season_label} · Official standings "
        "compared with internally computed results.",
    )

    validation = cached_standings_quality(league, season)

    if not validation.empty:
        v = validation.iloc[0]
        checked = int(v["teams_checked"] or 0)
        matched = int(v["points_matched"] or 0)
        mismatched = int(v["points_mismatched"] or 0)
        full = int(v["fully_reconciled"] or 0)

        v1, v2, v3, v4 = st.columns(4)
        reconciliation_cards = [
            (
                "TEAMS CHECKED",
                f"{checked:,}",
                "Teams with validation records",
                "#3159D9",
            ),
            (
                "POINTS MATCHED",
                f"{matched:,}",
                "Points match official standings",
                "#237A4B",
            ),
            (
                "POINTS MISMATCHED",
                f"{mismatched:,}",
                "Points need reconciliation",
                "#F04B27",
            ),
            (
                "FULL RECORD MATCHES",
                f"{full:,}",
                "Points, goals and results match",
                "#B0CF36",
            ),
        ]
        for column, card in zip([v1, v2, v3, v4], reconciliation_cards):
            with column:
                metric_card(*card)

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
            section_heading("RECONCILIATION ISSUES")
            issues_display = issues.rename(columns={
                "team_name": "Team",
                "official_points": "Official PTS",
                "computed_points": "Calculated PTS",
                "points_diff": "Points Difference",
                "official_goals_for": "Official GF",
                "computed_goals_for": "Calculated GF",
                "official_goals_against": "Official GA",
                "computed_goals_against": "Calculated GA",
                "official_won": "Official W",
                "computed_won": "Calculated W",
                "official_draw": "Official D",
                "computed_draw": "Calculated D",
                "official_lost": "Official L",
                "computed_lost": "Calculated L",
                "standings_source": "Standings Source",
            })
            st.dataframe(
                issues_display,
                width="stretch",
                hide_index=True,
                column_config={
                    "Team": st.column_config.TextColumn(width="medium"),
                    "Points Difference": st.column_config.NumberColumn(
                        format="%+d"
                    ),
                    "Standings Source": st.column_config.TextColumn(
                        width="medium"
                    ),
                    "Official PTS": st.column_config.NumberColumn(
                        format="localized"
                    ),
                    "Calculated PTS": st.column_config.NumberColumn(
                        format="localized"
                    ),
                    "Official GF": st.column_config.NumberColumn(
                        format="localized"
                    ),
                    "Calculated GF": st.column_config.NumberColumn(
                        format="localized"
                    ),
                    "Official GA": st.column_config.NumberColumn(
                        format="localized"
                    ),
                    "Calculated GA": st.column_config.NumberColumn(
                        format="localized"
                    ),
                    "Official W": st.column_config.NumberColumn(
                        format="localized"
                    ),
                    "Calculated W": st.column_config.NumberColumn(
                        format="localized"
                    ),
                    "Official D": st.column_config.NumberColumn(
                        format="localized"
                    ),
                    "Calculated D": st.column_config.NumberColumn(
                        format="localized"
                    ),
                    "Official L": st.column_config.NumberColumn(
                        format="localized"
                    ),
                    "Calculated L": st.column_config.NumberColumn(
                        format="localized"
                    ),
                },
            )

    st.divider()

    section_heading(
        "DATABASE INVENTORY",
        "Current record volumes across the core analytics tables.",
    )

    if not inventory.empty:
        inv_left, inv_right = st.columns([1.2, 1])

        with inv_left:
            inv_sorted = inventory.sort_values("records")
            max_records = float(inv_sorted["records"].max())
            fig_inventory = go.Figure(go.Bar(
                x=inv_sorted["records"],
                y=inv_sorted["table_name"],
                orientation="h",
                name="Records",
                marker=dict(color="#3159D9"),
                text=inv_sorted["records"].map(lambda v: f"{int(v):,}"),
                textposition="outside",
                cliponaxis=False,
                hovertemplate=(
                    "<b>%{y}</b><br>Records: %{x:,.0f}<extra></extra>"
                ),
            ))
            fig_inventory.update_layout(
                xaxis_title="Records",
                yaxis_title="Database Table",
                margin=dict(l=10, r=55, t=16, b=60),
            )
            fig_inventory.update_xaxes(
                tickformat=",.0f", range=[0, max_records * 1.15]
            )
            st.plotly_chart(
                style_plot(fig_inventory, 420, legend_title="Legend"),
                width="stretch",
            )

        with inv_right:
            st.dataframe(
                inventory.rename(columns={
                    "table_name": "Table",
                    "records": "Records"
                }),
                width="stretch",
                hide_index=True,
                column_config={
                    "Table": st.column_config.TextColumn(width="medium"),
                    "Records": st.column_config.NumberColumn(
                        format="localized"
                    ),
                },
            )

    st.divider()

    section_heading("REJECTED SOURCE RECORDS")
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
            hide_index=True,
            column_config={
                "Goal ID": st.column_config.NumberColumn(
                    format="localized"
                ),
                "Match ID": st.column_config.NumberColumn(
                    format="localized"
                ),
                "Source File": st.column_config.TextColumn(width="medium"),
                "Rejection Reason": st.column_config.TextColumn(width="large"),
                "Raw Source Record": st.column_config.TextColumn(width="large"),
            },
        )

    st.divider()

    section_heading("MODEL MONITORING NOTES")
    st.markdown("""
    - **Elo integrity:** The quality rules verify that each completed
      match has two team-rating records and that rating updates are
      zero-sum.
    - **Simulation integrity:** Validation rules check probability
      totals, simulation coverage and simulation counts.
    - **Standings reconciliation:** Official standings are compared
      against internally computed points, goals and match outcomes.
    - **Model report card:** Held-out Elo versus baseline Brier score,
      log loss, accuracy and calibration are reported on the
      Model Report Card page from `model_prediction_eval`.
    """)

    st.caption(
        "TOUCHLINE//IQ · Monitoring reflects the latest stored ETL "
        "and validation records. This operational status is global and is "
        "not filtered by competition, season, club, or matchday "
        f"({'all matchdays' if matchday is None else f'through matchday {matchday}'} selected)."
    )

def render_time_machine_table(
    league, season, league_name, season_label, matchday=None, team_id=None
):
    page_header(
        "TIME MACHINE",
        "THE TABLE.<br>ANY MATCHDAY.",
        f"{league_name} · {season_label} · Rebuilt from finished "
        "match results, one matchday at a time.",
    )

    available = cached_available_matchdays(league, season)
    goals_by_day = cached_matchday_goal_totals(
        league, season, matchday, team_id
    )
    progression = cached_points_progression(league, season, matchday)
    if team_id is not None and not progression.empty:
        progression = progression[
            progression["team_id"] == team_id
        ].copy()
    available_days = (
        available["matchday"].astype(int).tolist()
        if not available.empty else []
    )
    selected_matchday = (
        matchday if matchday is not None
        else max(available_days) if available_days else None
    )

    full_table = cached_time_machine_standings(league, season, matchday)
    table = full_table
    if team_id is not None and not table.empty:
        table = table[table["team_id"] == team_id].copy()

    if table.empty:
        st.warning("No finished matches found for this matchday.")
        return

    scenario_count = full_table[
        ["league_shortcut", "season_start_year"]
    ].drop_duplicates().shape[0]
    leaders = full_table[full_table["position"] == 1]
    leader_value = (
        leaders.iloc[0]["team"] if scenario_count == 1
        else f"{scenario_count} LEADERS"
    )
    leader_foot = (
        f"{int(leaders.iloc[0]['points'])} points"
        if scenario_count == 1
        else "Top club in each league-season; see the standings"
    )
    matches_played = 0
    goals_so_far = 0
    if not goals_by_day.empty:
        matches_played = int(goals_by_day["matches"].sum())
        goals_so_far = int(goals_by_day["goals"].sum())

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        metric_card(
            "MATCHDAY",
            selected_matchday if selected_matchday is not None else "ALL",
            f"{season_label} · {league_name}", "#F04B27"
        )
    with c2:
        metric_card(
            "MATCHES PLAYED", matches_played,
            (
                f"Completed fixtures through matchday {selected_matchday}"
                if matchday is not None
                else "Completed fixtures across all selected seasons"
            ),
            "#3159D9",
        )
    with c3:
        metric_card(
            "LEADER", leader_value,
            leader_foot, "#237A4B"
        )
    with c4:
        metric_card(
            "GOALS SCORED", goals_so_far,
            "Across completed matches in this scope", "#B0CF36"
        )

    st.markdown("")
    section_heading(
        "LEAGUE STANDINGS",
        (
            f"As of matchday {selected_matchday} / {season_label} / {league_name}"
            if matchday is not None
            else f"Latest completed results / {season_label} / {league_name}"
        ),
    )

    display = table.drop(columns=["team_id"]).rename(columns={
        "position": "Position",
        "league_shortcut": "League",
        "season_start_year": "Season Start",
        "team": "Team",
        "played": "Played",
        "won": "Won",
        "drawn": "Drawn",
        "lost": "Lost",
        "goals_for": "Goals For",
        "goals_against": "Goals Against",
        "goal_difference": "Goal Difference",
        "points": "Points",
    })

    st.dataframe(
        display,
        hide_index=True,
        width="stretch",
        height=640,
        column_config={
            "League": st.column_config.TextColumn(width="small"),
            "Season Start": st.column_config.NumberColumn(format="localized"),
            "Position": st.column_config.NumberColumn(width="small"),
            "Team": st.column_config.TextColumn(width="large"),
            "Goal Difference": st.column_config.NumberColumn(format="%+d"),
        },
    )

    left, right = st.columns([1.3, 1])

    with left:
        section_heading(
            "POINTS PROGRESSION",
            (
                "Points by matchday are pooled across every selected "
                "league-season."
                if league is None or season is None
                else "Each line shows a club's running points total as "
                "matchdays progress."
            ),
        )
        if not progression.empty:
            progression = progression.copy()
            progression["cumulative_points"] = pd.to_numeric(
                progression["cumulative_points"], errors="coerce"
            )
            scenarios = (
                table[["league_shortcut", "season_start_year"]]
                .drop_duplicates()
                .sort_values(
                    ["league_shortcut", "season_start_year"],
                    ascending=[True, False],
                )
            )
            scenario_options = {}
            for row in scenarios.itertuples(index=False):
                scenario_label = (
                    "ALL SELECTED SEASONS"
                    if pd.isna(row.season_start_year)
                    else (
                        f"{row.league_shortcut.upper()} · "
                        f"{int(row.season_start_year)}/"
                        f"{str(int(row.season_start_year) + 1)[-2:]}"
                    )
                )
                scenario_options[scenario_label] = (
                    row.league_shortcut,
                    (
                        None if pd.isna(row.season_start_year)
                        else int(row.season_start_year)
                    ),
                )

            if len(scenario_options) > 1:
                selected_scenario = st.selectbox(
                    "CHART LEAGUE-SEASON",
                    list(scenario_options),
                    key=f"time_machine_progress_scope_{league}_{season}",
                )
            else:
                selected_scenario = next(iter(scenario_options))
                st.caption(f"Showing {selected_scenario}")

            selected_league, selected_season = scenario_options[
                selected_scenario
            ]
            scope_table = table[
                (table["league_shortcut"] == selected_league)
                & (
                    table["season_start_year"].isna()
                    if pd.isna(selected_season)
                    else table["season_start_year"] == selected_season
                )
            ]
            top_teams = scope_table[scope_table["played"] > 0].head(6)
            team_ids = top_teams["team"].tolist()
            prog_subset = progression[
                (progression["league_shortcut"] == selected_league)
                & (
                    progression["season_start_year"].isna()
                    if pd.isna(selected_season)
                    else progression["season_start_year"] == selected_season
                )
                & (progression["team_name"].isin(team_ids))
            ].copy()
            short_names = top_teams.set_index("team")["short_name"]
            prog_subset["short_name"] = prog_subset["team_name"].map(
                short_names
            )

            if prog_subset.empty:
                st.caption("No points progression is available for this scope.")
            else:
                prog_fig = px.line(
                    prog_subset.sort_values(["short_name", "matchday"]),
                    x="matchday",
                    y="cumulative_points",
                    color="short_name",
                    color_discrete_sequence=[
                        "#F04B27",
                        "#3159D9",
                        "#237A4B",
                        "#B0CF36",
                        "#8C54A1",
                        "#E09F3E",
                    ],
                    markers=True,
                    line_shape="hv",
                    hover_name="team_name",
                    custom_data=["matchday_points"],
                    labels={
                        "matchday": "Matchday",
                        "cumulative_points": "Cumulative points",
                        "short_name": "Club",
                    },
                )
                prog_fig.update_traces(
                    line=dict(width=2.5),
                    marker=dict(size=6),
                    hovertemplate=(
                        "<b>%{hovertext}</b><br>"
                        "Matchday: %{x}<br>"
                        "Points this matchday: %{customdata[0]}<br>"
                        "Cumulative points: %{y}<extra></extra>"
                    ),
                )
                prog_fig.update_layout(
                    xaxis_title="Matchday",
                    yaxis_title="Cumulative points",
                    hovermode="x unified",
                    legend_title_text="Club",
                )
                prog_fig.update_xaxes(dtick=5)
                prog_fig.update_yaxes(
                    rangemode="tozero",
                    nticks=8,
                    tickformat=",.0f",
                )
                if matchday is not None:
                    prog_fig.add_vline(
                        x=selected_matchday,
                        line_dash="dash",
                        line_color="#F04B27",
                        annotation_text=f"Selected · MD {selected_matchday}",
                    )
                st.plotly_chart(
                    style_plot(prog_fig, 460, legend_title="Club"),
                    width="stretch",
                )
                st.caption(
                    "Hover over a point to see the points earned in that "
                    "matchday and the cumulative total."
                )
        else:
            st.caption("No points progression is available for this scope.")

    with right:
        section_heading(
            "GOALS PER MATCHDAY",
            "Total goals scored on each matchday across the selected scope.",
        )
        if not goals_by_day.empty:
            goals_fig = px.bar(
                goals_by_day,
                x="matchday",
                y="goals",
                labels={"matchday": "Matchday", "goals": "Goals"},
            )
            if matchday is not None:
                goals_fig.update_traces(marker_color="#F04B27")
            goals_fig.update_layout(showlegend=False)
            goals_fig.update_xaxes(dtick=2)
            st.plotly_chart(style_plot(goals_fig, 380), width="stretch")

    st.caption(
        "Standings are computed strictly from finished fact_match results "
        + (
        f"through matchday {selected_matchday}: "
        if matchday is not None else "for the latest completed results: "
        )
        + "3 points for a win, 1 for a draw, ranked by "
        "points, goal difference and goals scored."
    )


def render_match_predictor(
    league, season, league_name, season_label, matchday=None, team_id=None
):
    teams = cached_team_performance(league, season, matchday)[
        ["team_id", "team_name"]
    ].drop_duplicates(["team_id", "team_name"]).drop_duplicates("team_name")
    names = teams["team_name"].tolist()
    if len(names) < 2:
        st.warning("At least two teams are required.")
        return

    selected_club_index = next(
        (
            i for i, candidate_id in enumerate(teams["team_id"].tolist())
            if team_id is not None and int(candidate_id) == team_id
        ),
        None,
    )
    default_home = (
        selected_club_index
        if selected_club_index is not None
        else next((i for i, name in enumerate(names) if "Bayern" in name), 0)
    )
    default_away = next(
        (
            i for i, name in enumerate(names)
            if "Dortmund" in name and i != default_home
        ),
        next(i for i in range(len(names)) if i != default_home),
    )
    home_options = (
        [names[default_home]]
        if selected_club_index is not None else names
    )
    away_options = (
        [name for name in names if name != home_options[0]]
        if selected_club_index is not None else names
    )
    default_away_name = names[default_away]
    if default_away_name not in away_options:
        default_away_name = away_options[0]

    page_header(
        "MATCH PREDICTOR / ELO + POISSON",
        "WHAT HAPPENS<br>ON MATCHDAY?",
        f"{league_name} · {season_label} · "
        + (
            f"ratings through matchday {matchday} · "
            if matchday is not None else "latest selected-scope ratings · "
        )
        + "Win, draw and loss probabilities plus scoreline matrix.",
    )

    c1, c2 = st.columns(2)
    with c1:
        home_name = st.selectbox(
            "HOME TEAM",
            home_options,
            index=0 if selected_club_index is not None else default_home,
            key=f"predictor_home_{team_id}",
        )
    with c2:
        away_name = st.selectbox(
            "AWAY TEAM",
            away_options,
            index=away_options.index(default_away_name),
            key=f"predictor_away_{team_id}",
        )

    if home_name == away_name:
        st.error("Select two different teams for a fixture.")
        return

    team_lookup = teams.set_index("team_name")["team_id"]
    home_id = int(team_lookup[home_name])
    away_id = int(team_lookup[away_name])

    latest_home = cached_team_latest_elo(
        home_id, league, season, matchday
    )
    latest_away = cached_team_latest_elo(
        away_id, league, season, matchday
    )
    if latest_home.empty or latest_away.empty:
        st.warning("Elo ratings are unavailable for one of the selected teams.")
        return

    home_elo = float(latest_home.iloc[0]["rating_after"])
    away_elo = float(latest_away.iloc[0]["rating_after"])
    p_home, p_draw, p_away = elo_match_probabilities(home_elo, away_elo)

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        metric_card("HOME ELO", f"{home_elo:.1f}", home_name, "#3159D9")
    with k2:
        metric_card("AWAY ELO", f"{away_elo:.1f}", away_name, "#F04B27")
    with k3:
        metric_card(
            "ELO DIFFERENCE",
            f"{home_elo + ELO_HOME_BONUS - away_elo:+.1f}",
            f"Includes +{ELO_HOME_BONUS:.0f} home bonus",
            "#237A4B",
        )
    with k4:
        metric_card(
            "LEAGUE GOAL AVG",
            f"{float(cached_league_goal_average(league, season, matchday, team_id)['total_goals_avg']):.2f}",
            f"Historical goals per match · {league_name}",
            "#B0CF36",
        )

    st.markdown("")
    section_heading(
        "MATCH OUTCOME PROBABILITIES",
        "Elo expected score with the selected home bonus and "
        "training-set draw rate.",
    )

    p1, p2, p3 = st.columns(3)
    with p1:
        metric_card("HOME WIN PROBABILITY", f"{p_home * 100:.1f}%", home_name, "#237A4B")
    with p2:
        metric_card("DRAW PROBABILITY", f"{p_draw * 100:.1f}%", "Both teams level", "#B7D83F")
    with p3:
        metric_card("AWAY WIN PROBABILITY", f"{p_away * 100:.1f}%", away_name, "#F04B27")

    prob_df = pd.DataFrame({
        "Outcome": [
            f"Home win · {home_name}",
            "Draw",
            f"Away win · {away_name}",
        ],
        "Probability (%)": [p_home * 100, p_draw * 100, p_away * 100],
    })
    prob_fig = px.bar(
        prob_df,
        x="Outcome",
        y="Probability (%)",
        color="Outcome",
        text=prob_df["Probability (%)"].map(lambda x: f"{x:.1f}%"),
        color_discrete_map={
            f"Home win · {home_name}": "#237A4B",
            "Draw": "#B7D83F",
            f"Away win · {away_name}": "#F04B27",
        },
    )
    prob_fig.update_traces(textposition="outside", cliponaxis=False)
    prob_fig.update_yaxes(range=[0, max(70, prob_df["Probability (%)"].max() * 1.2)], ticksuffix="%")
    st.plotly_chart(
        style_plot(prob_fig, 360, legend_title="Outcome"),
        width="stretch",
    )

    total_goals = float(
        cached_league_goal_average(
            league, season, matchday, team_id
        )["total_goals_avg"]
    )
    lam_home, lam_away = fit_scoreline_lambdas(p_home, p_draw, total_goals)
    matrix = poisson_scoreline_matrix(lam_home, lam_away, max_goals=8)

    section_heading(
        "MOST LIKELY SCORELINES",
        f"Independent Poisson goals (λ home {lam_home:.2f}, λ away {lam_away:.2f}) "
        "scaled to the Elo outcome probabilities.",
    )

    scores = []
    for home_goals in range(matrix.shape[0]):
        for away_goals in range(matrix.shape[1]):
            scores.append({
                "Score": f"{home_goals} : {away_goals}",
                "Home Goals": home_goals,
                "Away Goals": away_goals,
                "Probability (%)": round(float(matrix[home_goals, away_goals]) * 100, 2),
            })
    top_scores = (
        pd.DataFrame(scores)
        .sort_values("Probability (%)", ascending=False)
        .head(8)
        .reset_index(drop=True)
    )
    top_scores.insert(0, "Rank", range(1, len(top_scores) + 1))
    st.dataframe(
        top_scores,
        hide_index=True,
        width="stretch",
        column_config={
            "Rank": st.column_config.NumberColumn(width="small"),
            "Probability (%)": st.column_config.NumberColumn(format="%.2f"),
        },
    )

    section_heading(
        "SCORELINE PROBABILITY HEATMAP",
        "Rows = away goals, columns = home goals. Values are match probabilities (%).",
    )

    heat_fig = go.Figure(data=go.Heatmap(
        z=matrix.T * 100,
        x=[str(i) for i in range(9)],
        y=[str(i) for i in range(9)],
        colorscale=[[0, "#F6F5F0"], [0.5, "#D8F36A"], [1, "#F04B27"]],
        text=[[f"{value * 100:.1f}%" for value in row] for row in matrix.T],
        texttemplate="%{text}",
        textfont=dict(size=9),
        colorbar=dict(title="Probability (%)", x=1.03, len=0.85, thickness=14),
        hovertemplate=(
            "Home goals: %{x}<br>Away goals: %{y}<br>"
            "Probability: %{z:.2f}%<extra></extra>"
        ),
    ))
    style_plot(heat_fig, 520)
    heat_fig.update_layout(
        xaxis_title="Home goals",
        yaxis_title="Away goals",
        yaxis=dict(autorange="reversed"),
        margin=dict(l=70, r=110, t=76, b=68),
    )
    st.plotly_chart(heat_fig, width="stretch")

    section_heading(
        "RECENT HEAD-TO-HEAD",
        "Latest completed meetings between these two clubs.",
    )
    h2h = cached_head_to_head(
        home_id, away_id, 5, league, season, matchday
    )
    if h2h.empty:
        st.caption("No completed meetings between these teams in the dataset.")
    else:
        h2h_display = h2h[[
            "kickoff_utc", "season_start_year",
            "home_team", "away_team", "home_goals_ft",
            "away_goals_ft", "result",
        ]].copy()
        h2h_display["Date"] = pd.to_datetime(
            h2h_display["kickoff_utc"]
        ).dt.strftime("%d %b %Y")
        h2h_display["Season"] = h2h_display["season_start_year"].apply(
            lambda x: f"{int(x)}/{str(int(x) + 1)[-2:]}"
        )
        h2h_display["Fixture"] = (
            h2h_display["home_team"]
            + " " + h2h_display["home_goals_ft"].astype(int).astype(str)
            + " : " + h2h_display["away_goals_ft"].astype(int).astype(str)
            + " " + h2h_display["away_team"]
        )
        st.dataframe(
            h2h_display[["Date", "Season", "Fixture", "result"]].rename(
                columns={"result": "Result"}
            ),
            hide_index=True,
            width="stretch",
        )

    st.caption(
        "Method: probabilities use the stored Elo ratings, the fitted "
        f"+{ELO_HOME_BONUS:.0f}-point selected home bonus and the "
        f"{ELO_DRAW_RATE * 100:.2f}% draw rate calculated on 2010–2018. "
        "Scoreline means are calibrated so the Poisson grid matches the "
        "Elo home/draw probabilities at the historical goals-per-match rate."
    )


def render_home_advantage_lab(
    league, season, league_name, season_label, matchday=None, team_id=None
):
    combined_scope = league is None or season is None
    by_season = cached_home_advantage_seasons(
        league, season, matchday, team_id
    )
    covid = cached_covid_comparison(league, matchday, team_id)

    page_header(
        "HOME ADVANTAGE LAB / 2010-2025",
        "DOES HOME<br>STILL MATTER?",
        f"{league_name} · {season_label} · Home, draw and away trends "
        "with 2020/21 highlighted.",
    )

    if by_season.empty:
        st.warning("No home advantage data is available.")
        return

    by_season = by_season.copy()
    if combined_scope:
        by_season["season_label"] = (
            "ALL SELECTED COMPETITIONS"
            if league is None and season is not None
            else "ALL SELECTED SEASONS"
        )
    else:
        by_season["season_label"] = by_season["season_start_year"].apply(
            lambda x: f"{int(x)}/{str(int(x) + 1)[-2:]}"
        )
    covid_season = by_season[
        by_season["season_start_year"] == 2020
    ]
    total_matches = int(by_season["matches"].sum())
    overall = (
        float(
            (by_season["home_win_pct"] * by_season["matches"]).sum()
            / total_matches
        )
        if total_matches > 0 else 0.0
    )
    for col in ["home_win_pct", "draw_pct", "away_win_pct"]:
        by_season[col] = pd.to_numeric(by_season[col], errors="coerce")

    selected_season_row = (
        by_season[by_season["season_start_year"] == season].iloc[0]
        if season is not None
        and season in by_season["season_start_year"].values
        else None
    )
    primary_row = (
        by_season.iloc[0] if combined_scope
        else selected_season_row
        if selected_season_row is not None
        else covid_season.iloc[0] if not covid_season.empty else None
    )
    primary_label = (
        "COMBINED HOME WIN %"
        if combined_scope
        else (
            "SELECTED SEASON HOME WIN %"
            if selected_season_row is not None
            else "2020/21 HOME WIN %"
        )
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        metric_card(
            primary_label,
            (
                f"{float(primary_row['home_win_pct']):.1f}%"
                if primary_row is not None else "N/A"
            ),
            (
                f"{primary_row['season_label']} · {league_name}"
                if primary_row is not None
                else "2020/21 is outside the selected season scope"
            ),
            "#F04B27",
        )
    with c2:
        metric_card(
            "MATCHES ANALYSED" if combined_scope else "MATCH-WEIGHTED AVG",
            (
                f"{total_matches:,}"
                if combined_scope else f"{overall:.1f}%"
            ),
            (
                f"Completed fixtures · {league_name}"
                if combined_scope
                else f"Home win rate across {total_matches:,} matches · {league_name}"
            ),
            "#3159D9",
        )
    with c3:
        metric_card(
            "COMBINED DRAW RATE" if combined_scope else "LOWEST HOME WIN %",
            (
                f"{float(by_season.iloc[0]['draw_pct']):.1f}%"
                if combined_scope
                else f"{by_season['home_win_pct'].min():.1f}%"
            ),
            (
                f"Across {total_matches:,} completed matches"
                if combined_scope
                else by_season.loc[
                    by_season["home_win_pct"].idxmin(), "season_label"
                ]
            ),
            "#237A4B",
        )
    with c4:
        metric_card(
            "COMBINED AWAY WIN RATE" if combined_scope else "HIGHEST HOME WIN %",
            (
                f"{float(by_season.iloc[0]['away_win_pct']):.1f}%"
                if combined_scope
                else f"{by_season['home_win_pct'].max():.1f}%"
            ),
            (
                f"Across {total_matches:,} completed matches"
                if combined_scope
                else by_season.loc[
                    by_season["home_win_pct"].idxmax(), "season_label"
                ]
            ),
            "#B0CF36",
        )

    if selected_season_row is not None:
        st.caption(
            f"SELECTED SEASON · {selected_season_row['season_label']}: "
            f"{float(selected_season_row['home_win_pct']):.1f}% home wins, "
            f"{float(selected_season_row['draw_pct']):.1f}% draws, "
            f"{float(selected_season_row['away_win_pct']):.1f}% away wins "
            f"across {int(selected_season_row['matches']):,} matches."
        )
    else:
        st.caption(
            "SCOPE · Displayed season trend and KPIs follow the selected "
            "league, season and matchday filters."
        )

    series_specs = [
        ("home_win_pct", "Home Win %", "#F04B27"),
        ("draw_pct", "Draw %", "#B7D83F"),
        ("away_win_pct", "Away Win %", "#3159D9"),
    ]
    if combined_scope:
        section_heading(
            "COMBINED MATCH OUTCOMES",
            "Match-weighted outcome percentages across every selected match.",
        )
        outcome_mix = pd.DataFrame([
            {
                "Outcome": label,
                "Share": float(by_season.iloc[0][column]),
            }
            for column, label, _ in series_specs
        ])
        trend_fig = px.bar(
            outcome_mix,
            x="Outcome",
            y="Share",
            color="Outcome",
            color_discrete_map={
                label: color for _, label, color in series_specs
            },
            text=outcome_mix["Share"].map(lambda value: f"{value:.1f}%"),
        )
        trend_fig.update_traces(textposition="outside", cliponaxis=False)
        trend_fig.update_layout(showlegend=False, yaxis_title="Share of matches (%)")
        trend_fig.update_yaxes(ticksuffix="%", rangemode="tozero")
    else:
        section_heading(
            "SEASON-WISE HOME / DRAW / AWAY WIN %",
            "2020/21 is highlighted with a vertical marker.",
        )
        trend_fig = go.Figure()
        for column, name, color in series_specs:
            trend_fig.add_trace(go.Scatter(
                x=by_season["season_start_year"],
                y=by_season[column],
                mode="lines+markers",
                name=name,
                line=dict(color=color, width=2.5),
                marker=dict(size=7, color=color),
                customdata=by_season["season_label"],
                hovertemplate=(
                    f"<b>{name}</b><br>Season: %{{customdata}}<br>"
                    "Share: %{y:.1f}%<extra></extra>"
                ),
            ))
        if season == 2020:
            trend_fig.add_vline(
                x=2020,
                line_color="#171916",
                line_dash="dash",
                line_width=2,
                annotation_text="2020/21 · COVID",
                annotation_position="top",
            )
        trend_fig.update_layout(
            xaxis_title="Season",
            yaxis_title="Share of matches (%)",
            hovermode="x unified",
            xaxis=dict(
                tickmode="array",
                tickvals=by_season["season_start_year"],
                ticktext=by_season["season_label"],
            ),
        )
        trend_fig.update_yaxes(ticksuffix="%", rangemode="tozero")
    st.plotly_chart(
        style_plot(trend_fig, 430, legend_title="Outcome"),
        width="stretch",
    )

    st.dataframe(
        by_season.rename(columns={
            "season_start_year": "Season Start",
            "season_label": "Season",
            "matches": "Matches",
            "home_win_pct": "Home Win %",
            "draw_pct": "Draw %",
            "away_win_pct": "Away Win %",
            "empty_or_null_attendance": "0/NULL Attendance",
            "avg_attendance": "Avg Attendance",
        })[[
            "Season", "Matches", "Home Win %", "Draw %",
            "Away Win %", "0/NULL Attendance", "Avg Attendance",
        ]],
        hide_index=True,
        width="stretch",
    )

    section_heading(
        "BEFORE VS DURING VS AFTER COVID",
        "Historical context across seasons; this comparison is not restricted "
        "to the selected season.",
    )

    if covid.empty:
        st.caption("No COVID-era comparison records are available.")
        return

    covid = covid.copy()
    for col in ["home_win_pct", "draw_pct", "away_win_pct", "avg_attendance"]:
        covid[col] = pd.to_numeric(covid[col], errors="coerce")

    comparison_fig = go.Figure()
    for column, name, color in series_specs:
        comparison_fig.add_trace(go.Bar(
            x=covid["segment"],
            y=covid[column],
            name=name,
            marker_color=color,
            text=covid[column].map(lambda x: f"{x:.1f}%"),
            textposition="outside",
            hovertemplate=(
                f"<b>{name}</b><br>%{{x}}<br>Share: %{{y:.1f}}%"
                "<extra></extra>"
            ),
        ))
    comparison_fig.update_layout(
        barmode="group",
        xaxis_title="Period",
        yaxis_title="Share of matches (%)",
    )
    comparison_fig.update_yaxes(ticksuffix="%", range=[0, 90])
    st.plotly_chart(
        style_plot(comparison_fig, 430, legend_title="Outcome"),
        width="stretch",
    )

    st.dataframe(
        covid.drop(columns=["sort_order"]).rename(columns={
            "segment": "Segment",
            "matches": "Matches",
            "home_win_pct": "Home Win %",
            "draw_pct": "Draw %",
            "away_win_pct": "Away Win %",
            "avg_attendance": "Avg Attendance",
            "zero_attendance": "Zero Attendance",
        }),
        hide_index=True,
        width="stretch",
    )

    section_heading(
        "ATTENDANCE CONTEXT",
        "Reported average attendance and matches with 0 or NULL attendance.",
    )
    att_fig = go.Figure()
    att_fig.add_trace(go.Bar(
        x=by_season["season_label"],
        y=by_season["avg_attendance"],
        name="Average reported attendance",
        marker_color="#3159D9",
    ))
    att_fig.add_trace(go.Scatter(
        x=by_season["season_label"],
        y=by_season["empty_or_null_attendance"],
        name="Matches with 0 or NULL attendance",
        mode="lines+markers",
        yaxis="y2",
        line=dict(color="#F04B27", width=2.5),
        marker=dict(size=8),
    ))
    attendance_values = pd.to_numeric(
        by_season["avg_attendance"], errors="coerce"
    ).dropna()
    empty_values = pd.to_numeric(
        by_season["empty_or_null_attendance"], errors="coerce"
    ).dropna()
    attendance_max = float(attendance_values.max()) if not attendance_values.empty else 0
    empty_max = float(empty_values.max()) if not empty_values.empty else 0
    att_fig.update_layout(
        yaxis=dict(
            title="Average attendance",
            rangemode="tozero",
            range=[0, attendance_max * 1.15 if attendance_max > 0 else 1],
            tickformat=",.0f",
        ),
        yaxis2=dict(
            title="0/NULL attendance matches",
            overlaying="y",
            side="right",
            showgrid=False,
            rangemode="tozero",
            range=[0, empty_max * 1.15 if empty_max > 0 else 1],
            tickformat=",.0f",
        ),
        hovermode="x unified",
    )
    st.plotly_chart(
        style_plot(att_fig, 360, legend_title="Series"),
        width="stretch",
    )

    if not covid_season.empty:
        covid_2020 = covid_season.iloc[0]
        st.caption(
            "CAUTION · Attendance is volunteer-entered and frequently NULL "
            "in several seasons, so 0/NULL is not a perfect proxy for an "
            "empty stadium outside 2020/21. In the 2020/21 scope, "
            f"{int(covid_2020['empty_or_null_attendance'])} of "
            f"{int(covid_2020['matches'])} matches have 0 or NULL attendance."
        )


def render_model_report_card(
    league, season, league_name, season_label, matchday=None, team_id=None
):
    scope = cached_model_scope()
    page_header(
        "MODEL REPORT CARD / HELD-OUT TEST",
        "HOW GOOD IS<br>THE MODEL?",
        f"Elo versus historical baseline on held-out "
        f"{int(scope['first_test_season'])}–{int(scope['last_test_season'])} "
        f"matches · {league_name} · {season_label}.",
    )

    st.caption(
        f"EVALUATION SCOPE · {league_name} · {season_label} · "
        + (
            f"matches through matchday {matchday}"
            if matchday is not None else "all matchdays"
        )
    )

    metrics = cached_model_metrics(league, season, matchday, team_id)
    calibration = cached_model_calibration(
        league, season, matchday, team_id
    )
    buckets = cached_model_prediction_buckets(
        league, season, matchday, team_id
    )

    if metrics.empty:
        st.warning("No evaluation results are available for this scope.")
        return

    elo_metrics = metrics[metrics["model"] == "Elo model"].iloc[0]
    base_metrics = metrics[metrics["model"] == "Historical baseline"].iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        metric_card(
            "ELO BRIER SCORE",
            f"{float(elo_metrics['brier_score']):.4f}",
            "Lower is better",
            "#237A4B",
        )
    with c2:
        metric_card(
            "BASELINE BRIER SCORE",
            f"{float(base_metrics['brier_score']):.4f}",
            "Historical home/draw/away rates",
            "#F04B27",
        )
    with c3:
        metric_card(
            "ELO LOG LOSS",
            f"{float(elo_metrics['log_loss']):.4f}",
            f"Baseline {float(base_metrics['log_loss']):.4f}",
            "#3159D9",
        )
    with c4:
        metric_card(
            "ELO PREDICTION ACCURACY",
            f"{float(elo_metrics['accuracy_pct']):.1f}%",
            f"Baseline {float(base_metrics['accuracy_pct']):.1f}%",
            "#B0CF36",
        )

    st.markdown("")
    section_heading(
        "ELO MODEL VS BASELINE PERFORMANCE",
        f"Trained/calibrated on 2010–2018, evaluated on held-out 2019–2025 "
        f"({int(elo_metrics['matches']):,} matches).",
    )

    metric_table = metrics.rename(columns={
        "model": "Model",
        "matches": "Matches",
        "brier_score": "Brier Score (multi-class)",
        "log_loss": "Log Loss",
        "accuracy_pct": "Prediction Accuracy (%)",
    })
    st.dataframe(
        metric_table,
        hide_index=True,
        width="stretch",
        column_config={
            "Brier Score (multi-class)": st.column_config.NumberColumn(format="%.5f"),
            "Log Loss": st.column_config.NumberColumn(format="%.5f"),
            "Prediction Accuracy (%)": st.column_config.NumberColumn(format="%.2f"),
        },
    )

    metrics_by_model = metrics.set_index("model")
    metric_specs = [
        ("brier_score", "Brier Score", "{:.4f}"),
        ("log_loss", "Log Loss", "{:.4f}"),
        ("accuracy_pct", "Accuracy (%)", "{:.1f}%"),
    ]
    model_colors = [
        ("Elo model", "#237A4B"),
        ("Historical baseline", "#F04B27"),
    ]
    compare_fig = make_subplots(
        rows=1,
        cols=3,
        subplot_titles=[spec[1] for spec in metric_specs],
    )
    for col_idx, (column, axis_title, text_format) in enumerate(
        metric_specs, start=1
    ):
        for model_name, color in model_colors:
            value = float(metrics_by_model.loc[model_name, column])
            compare_fig.add_trace(
                go.Bar(
                    x=[model_name],
                    y=[value],
                    name=model_name,
                    legendgroup=model_name,
                    showlegend=(col_idx == 1),
                    marker=dict(color=color),
                    text=[text_format.format(value)],
                    textposition="outside",
                    cliponaxis=False,
                    hovertemplate=(
                        f"<b>{model_name}</b><br>"
                        f"{axis_title}: {text_format.format(value)}"
                        "<extra></extra>"
                    ),
                ),
                row=1,
                col=col_idx,
            )
        max_value = float(metrics_by_model[column].max())
        compare_fig.update_yaxes(
            title_text=axis_title,
            range=[0, max_value * 1.2],
            row=1,
            col=col_idx,
        )
    compare_fig.update_layout(
        barmode="group",
        showlegend=True,
        height=390,
        margin=dict(l=65, r=30, t=100, b=60),
    )
    st.plotly_chart(
        style_plot(compare_fig, 390, legend_title="Model"),
        width="stretch",
    )

    section_heading(
        "CALIBRATION CURVE",
        "Predicted probability vs actual outcome frequency by 10-point buckets.",
    )

    calib = calibration.copy()
    for col in ["predicted_probability", "actual_frequency"]:
        calib[col] = pd.to_numeric(calib[col], errors="coerce")

    outcome_choice = st.selectbox(
        "OUTCOME CLASS",
        ["Home", "Draw", "Away"],
        key="model_report_outcome",
    )
    outcome_key = outcome_choice.lower()
    calib_subset = calib[calib["outcome_class"] == outcome_key]

    curve_fig = go.Figure()
    curve_fig.add_trace(go.Scatter(
        x=[0, 1],
        y=[0, 1],
        mode="lines",
        name="Perfect calibration",
        line=dict(color="#777C73", dash="dash", width=2),
    ))
    for model_name, color in [
        ("elo", "#237A4B"),
        ("historical_baseline", "#F04B27"),
    ]:
        subset = calib_subset[calib_subset["model"] == model_name]
        if subset.empty:
            continue
        label = (
            "Elo model" if model_name == "elo" else "Historical baseline"
        )
        curve_fig.add_trace(go.Scatter(
            x=subset["predicted_probability"],
            y=subset["actual_frequency"],
            mode="lines+markers",
            name=label,
            line=dict(color=color, width=2.5),
            marker=dict(size=9, color=color),
            customdata=subset[["matches", "bin_lower", "bin_upper"]],
            hovertemplate=(
                f"<b>{label} · {outcome_choice}</b><br>"
                "Predicted: %{x:.1%}<br>"
                "Actual: %{y:.1%}<br>"
                "Matches in bucket: %{customdata[0]}<extra></extra>"
            ),
        ))
    curve_fig.update_layout(
        xaxis_title="Predicted probability",
        yaxis_title="Actual outcome frequency",
    )
    curve_fig.update_xaxes(range=[0, 1], ticksuffix="%", tickformat=".0%")
    curve_fig.update_yaxes(range=[0, 1], ticksuffix="%", tickformat=".0%")
    st.plotly_chart(
        style_plot(curve_fig, 450, legend_title="Series"),
        width="stretch",
    )

    section_heading(
        "PREDICTED PROBABILITY VS ACTUAL RESULTS",
        f"Bucket-level reliability table for {outcome_choice.lower()} outcomes "
        "across the selected evaluation scope.",
    )

    bucket_table = buckets[
        buckets["outcome_class"] == outcome_choice
    ].copy()
    if bucket_table.empty:
        st.caption("No probability buckets are available for this scope.")
    else:
        bucket_table["bin_label"] = (
            bucket_table["bin_lower"].map(lambda x: f"{float(x):.1f}")
            + " – "
            + bucket_table["bin_upper"].map(lambda x: f"{float(x):.1f}")
        )
        bucket_table["gap"] = (
            bucket_table["actual_frequency"]
            - bucket_table["predicted_probability"]
        )
        st.dataframe(
            bucket_table[[
                "model", "bin_label", "matches",
                "predicted_probability", "actual_frequency", "gap",
            ]].rename(columns={
                "model": "Model",
                "bin_label": "Predicted Probability Bucket",
                "matches": "Matches",
                "predicted_probability": "Mean Predicted",
                "actual_frequency": "Actual Frequency",
                "gap": "Actual - Predicted",
            }),
            hide_index=True,
            width="stretch",
            column_config={
                "Mean Predicted": st.column_config.NumberColumn(format="%.4f"),
                "Actual Frequency": st.column_config.NumberColumn(format="%.4f"),
                "Actual - Predicted": st.column_config.NumberColumn(format="%+.4f"),
            },
        )

    st.caption(
        "Multi-class Brier score is the mean sum of squared errors across "
        "home, draw and away probabilities. Log loss uses the probability "
        "assigned to the actual outcome. Both are evaluated only on "
        "2019–2025 matches that were never used for parameter fitting."
    )


def main():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        seasons_by_league = cached_filter_options()
        leagues = list(seasons_by_league)

        if not leagues:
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
            ["All"] + leagues,
            index=1,
            format_func=lambda x: (
                "All Leagues" if x == "All"
                else ("Bundesliga 1" if x == "bl1" else "Bundesliga 2")
            ),
        )

        if league == "All":
            available_seasons = sorted({
                year
                for years in seasons_by_league.values()
                for year in years
            })
        else:
            available_seasons = seasons_by_league.get(league, [])

        if not available_seasons:
            st.error("No completed seasons are available for this league.")
            st.stop()

        season = st.selectbox(
            "Season",
            ["All"] + available_seasons,
            index=1,
            format_func=lambda x: (
                "All Seasons" if x == "All"
                else f"{x}/{str(x + 1)[-2:]}"
            ),
        )

        selected_league = None if league == "All" else league
        selected_season = None if season == "All" else season
        club_options = cached_club_options(
            selected_league, selected_season
        )
        club_lookup = {
            int(row.team_id): row.team_name
            for row in club_options.itertuples(index=False)
        }
        selected_club_id = st.selectbox(
            "Club",
            [None] + list(club_lookup),
            format_func=lambda value: (
                "All Clubs" if value is None else club_lookup[value]
            ),
            key=f"competition_club_{league}_{season}",
        )
        matchday_data = cached_available_matchdays(
            selected_league, selected_season
        )
        available_matchdays = (
            sorted(matchday_data["matchday"].dropna().astype(int).unique())
            if not matchday_data.empty else []
        )
        matchday_choice = st.selectbox(
            "Matchday",
            ["All"] + available_matchdays,
            format_func=lambda value: (
                "All Matchdays" if value == "All"
                else f"Through Matchday {value}"
            ),
            key="competition_matchday",
        )
        matchday_value = (
            None if matchday_choice == "All" else int(matchday_choice)
        )

        st.markdown("---")

        st.markdown("**FINAL OUTPUT PAGES**")
        page = st.radio(
            "NAVIGATION",
            [
                "Time Machine Table",
                "Team Profile",
                "Goal Intelligence",
                "Match Predictor",
                "Title & Relegation Race",
                "Home Advantage Lab",
                "Model Report Card",
                "Data Health",
            ],
            key="main_navigation",
        )

        st.markdown("---")
        st.caption("DATA SOURCE · PostgreSQL")
        st.caption("OPENLIGADB · 2010–2025")
        st.caption("TOUCHLINE//IQ | ANALYTICS")

    league_value = None if league == "All" else league
    season_value = None if season == "All" else season

    if league_value is None:
        league_name = "ALL LEAGUES (BL1 + BL2)"
    else:
        league_name = "BUNDESLIGA 1" if league_value == "bl1" else "BUNDESLIGA 2"

    if season_value is None:
        first_year = min(available_seasons)
        last_year = max(available_seasons)
        season_label = (
            f"ALL SEASONS ({first_year}/{str(first_year + 1)[-2:]}"
            f"–{last_year}/{str(last_year + 1)[-2:]})"
        )
    else:
        season_label = f"{season_value}/{str(season_value + 1)[-2:]}"

    pages = {
        "Time Machine Table": render_time_machine_table,
        "Team Profile": render_team_profile,
        "Goal Intelligence": render_goal_intelligence,
        "Match Predictor": render_match_predictor,
        "Title & Relegation Race": render_title_relegation_race,
        "Home Advantage Lab": render_home_advantage_lab,
        "Model Report Card": render_model_report_card,
        "Data Health": render_data_health,
    }

    page_arguments = (
        league_value,
        season_value,
        league_name,
        season_label,
        matchday_value,
    )
    if page == "Data Health":
        pages[page](*page_arguments)
    else:
        pages[page](*page_arguments, selected_club_id)
    st.stop()


def render_overview(league, season, league_name, season_label):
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
            width="stretch",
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
            width="stretch",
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
    pooled_standings_scope = league is None or season is None
    section_heading(
        "LEAGUE TABLE",
        (
            f"Pooled/cumulative standings / {season_label} / {league_name}"
            if pooled_standings_scope
            else f"Official standings / {season_label} / {league_name}"
        ),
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
            width="stretch",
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











