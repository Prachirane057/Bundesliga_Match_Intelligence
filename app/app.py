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
