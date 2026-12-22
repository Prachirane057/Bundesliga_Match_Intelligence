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









