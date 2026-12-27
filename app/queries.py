# TOUCHLINE//IQ - Database query layer

import pandas as pd
from sqlalchemy import text
from src.db import engine


def read_query(sql, params=None):
    with engine.connect() as connection:
        return pd.read_sql_query(text(sql), connection, params=params or {})


def _scope(value):
    if value is None:
        return None
    text_value = str(value).strip()
    if text_value.lower() in ("", "all", "all leagues", "all seasons"):
        return None
    return value


def _matchday_scope(value):
    if value is None:
        return None
    if str(value).strip().lower() in ("", "all", "all matchdays"):
        return None
    return int(value)


def _pool_team_totals(frame):
    if frame.empty:
        return frame

    pooled = frame.groupby(
        ["team_id", "team", "short_name"], as_index=False
    ).agg({
        "played": "sum",
        "won": "sum",
        "drawn": "sum",
        "lost": "sum",
        "goals_for": "sum",
        "goals_against": "sum",
        "goal_difference": "sum",
        "points": "sum",
    })
    pooled["league_shortcut"] = (
        frame["league_shortcut"].iloc[0]
        if frame["league_shortcut"].nunique() == 1 else "all"
    )
    pooled["season_start_year"] = (
        frame["season_start_year"].iloc[0]
        if frame["season_start_year"].nunique() == 1 else None
    )
    pooled = pooled.sort_values(
        ["points", "goal_difference", "goals_for", "team"],
        ascending=[False, False, False, True],
    ).reset_index(drop=True)
    pooled.insert(0, "position", range(1, len(pooled) + 1))
    return pooled


def _pool_simulation_rows(frame, group_columns):
    if frame.empty:
        return frame

    records = []
    total_scenarios = frame[
        ["league_shortcut", "season_start_year"]
    ].drop_duplicates().shape[0]
    for _, group in frame.groupby(group_columns, dropna=False, sort=False):
        record = group.iloc[0].to_dict()
        weights = pd.to_numeric(group["n_sims"], errors="coerce").fillna(0)
        for column in ("expected_points", "p_title", "p_top4", "p_relegation"):
            values = pd.to_numeric(group[column], errors="coerce")
            valid = values.notna() & weights.gt(0)
            record[column] = (
                (values[valid] * weights[valid]).sum() / weights[valid].sum()
                if valid.any() else pd.NA
            )
        record["n_sims"] = int(weights.sum())
        record["scenario_count"] = int(total_scenarios)
        record["club_scenario_count"] = int(
            group[["league_shortcut", "season_start_year"]]
            .drop_duplicates()
            .shape[0]
        )
        if "as_of_matchday" in frame.columns:
            record["snapshot_round_count"] = int(
                frame["as_of_matchday"].nunique()
            )
        records.append(record)

    pooled = pd.DataFrame.from_records(records)
    pooled["league_shortcut"] = (
        frame["league_shortcut"].iloc[0]
        if frame["league_shortcut"].nunique() == 1 else "all"
    )
    pooled["season_start_year"] = (
        frame["season_start_year"].iloc[0]
        if frame["season_start_year"].nunique() == 1 else None
    )
    pooled["scenario_label"] = pooled["team_name"]
    return pooled


def get_filter_options():
    combinations = read_query("""
        SELECT DISTINCT league_shortcut, season_start_year
        FROM fact_match
        WHERE is_finished = TRUE
          AND home_goals_ft IS NOT NULL
          AND away_goals_ft IS NOT NULL
        ORDER BY league_shortcut, season_start_year DESC
    """)

    options = {}
    for row in combinations.itertuples(index=False):
        options.setdefault(row.league_shortcut, []).append(
            int(row.season_start_year)
        )
    return options


def get_club_options(league=None, season=None):
    league = _scope(league)
    season = _scope(season)
    return read_query("""
        WITH participating_teams AS (
            SELECT home_team_id AS team_id
            FROM fact_match
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
            UNION
            SELECT away_team_id AS team_id
            FROM fact_match
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
        )
        SELECT t.team_id, t.team_name
        FROM participating_teams p
        JOIN dim_team t ON t.team_id = p.team_id
        ORDER BY t.team_name
    """, {"league": league, "season": season})


def get_overview_metrics(league, season):
    return read_query("""
        SELECT
            COUNT(*) AS matches,
            (
                SELECT COUNT(DISTINCT team_id)
                FROM (
                    SELECT home_team_id AS team_id
                    FROM fact_match
                    WHERE league_shortcut = :league
                      AND season_start_year = :season
                      AND is_finished = TRUE
                      AND home_goals_ft IS NOT NULL
                      AND away_goals_ft IS NOT NULL
                    UNION
                    SELECT away_team_id AS team_id
                    FROM fact_match
                    WHERE league_shortcut = :league
                      AND season_start_year = :season
                      AND is_finished = TRUE
                      AND home_goals_ft IS NOT NULL
                      AND away_goals_ft IS NOT NULL
                ) scoped_teams
            ) AS team_appearances,
            COALESCE(SUM(home_goals_ft + away_goals_ft), 0) AS goals,
            ROUND(
                AVG(home_goals_ft + away_goals_ft)::numeric, 2
            ) AS goals_per_match,
            COUNT(*) FILTER (
                WHERE home_goals_ft > away_goals_ft
            ) AS home_wins,
            COUNT(*) FILTER (
                WHERE home_goals_ft = away_goals_ft
            ) AS draws,
            COUNT(*) FILTER (
                WHERE home_goals_ft < away_goals_ft
            ) AS away_wins,
            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE home_goals_ft > away_goals_ft
                ) / NULLIF(COUNT(*), 0), 1
            ) AS home_win_pct,
            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE home_goals_ft = away_goals_ft
                ) / NULLIF(COUNT(*), 0), 1
            ) AS draw_pct,
            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE home_goals_ft < away_goals_ft
                ) / NULLIF(COUNT(*), 0), 1
            ) AS away_win_pct
        FROM fact_match
        WHERE league_shortcut = :league
          AND season_start_year = :season
          AND is_finished = TRUE
          AND home_goals_ft IS NOT NULL
          AND away_goals_ft IS NOT NULL
    """, {"league": league, "season": season}).iloc[0]


def get_season_trend(league):
    return read_query("""
        SELECT
            season_start_year,
            COUNT(*) AS matches,
            SUM(home_goals_ft + away_goals_ft) AS goals,
            ROUND(
                AVG(home_goals_ft + away_goals_ft)::numeric, 2
            ) AS goals_per_match,
            ROUND(
                100.0 * AVG(
                    CASE WHEN home_goals_ft > away_goals_ft
                    THEN 1.0 ELSE 0.0 END
                ), 1
            ) AS home_win_pct,
            ROUND(
                AVG(home_goals_ft - away_goals_ft)::numeric, 2
            ) AS home_goal_difference
        FROM fact_match
        WHERE league_shortcut = :league
          AND is_finished = TRUE
          AND home_goals_ft IS NOT NULL
          AND away_goals_ft IS NOT NULL
        GROUP BY season_start_year
        ORDER BY season_start_year
    """, {"league": league})


def get_standings(league, season):
    return read_query("""
        SELECT
            t.team_name AS team,
            v.official_matches AS played,
            v.official_won AS wins,
            v.official_draw AS draws,
            v.official_lost AS losses,
            v.official_goals_for AS goals_for,
            v.official_goals_against AS goals_against,
            v.official_goal_difference AS goal_difference,
            v.official_points AS points,
            v.standings_source AS source
        FROM table_validation v
        JOIN dim_team t ON t.team_id = v.team_id
        WHERE v.league_shortcut = :league
          AND v.season_start_year = :season
        ORDER BY
            v.official_points DESC,
            v.official_goal_difference DESC,
            v.official_goals_for DESC,
            t.team_name
    """, {"league": league, "season": season})


def get_recent_matches(league, season, limit=12):
    return read_query("""
        SELECT
            m.kickoff_utc,
            m.matchday,
            h.team_name AS home_team,
            a.team_name AS away_team,
            m.home_goals_ft AS home_goals,
            m.away_goals_ft AS away_goals,
            CASE
                WHEN m.home_goals_ft > m.away_goals_ft THEN 'HOME WIN'
                WHEN m.home_goals_ft < m.away_goals_ft THEN 'AWAY WIN'
                ELSE 'DRAW'
            END AS result
        FROM fact_match m
        JOIN dim_team h ON h.team_id = m.home_team_id
        JOIN dim_team a ON a.team_id = m.away_team_id
        WHERE m.league_shortcut = :league
          AND m.season_start_year = :season
          AND m.is_finished = TRUE
          AND m.home_goals_ft IS NOT NULL
          AND m.away_goals_ft IS NOT NULL
        ORDER BY m.kickoff_utc DESC, m.match_id DESC
        LIMIT :limit
    """, {"league": league, "season": season, "limit": limit})


def get_database_counts():
    return read_query("""
        SELECT
            (SELECT COUNT(*) FROM fact_match) AS matches,
            (SELECT COUNT(*) FROM fact_goal) AS goals,
            (SELECT COUNT(*) FROM dim_team) AS teams,
            (SELECT COUNT(*) FROM dim_venue) AS venues,
            (SELECT COUNT(*) FROM elo_rating) AS elo_records,
            (SELECT COUNT(*) FROM sim_results) AS simulation_records
    """).iloc[0]

# ============================================================
# TEAM INTELLIGENCE QUERIES
# ============================================================

def get_team_performance(league, season, matchday=None):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    performance = read_query("""
        WITH team_match_results AS (
            SELECT
                league_shortcut,
                season_start_year,
                home_team_id AS team_id,
                home_goals_ft AS goals_for,
                away_goals_ft AS goals_against,
                CASE
                    WHEN home_goals_ft > away_goals_ft THEN 'W'
                    WHEN home_goals_ft = away_goals_ft THEN 'D'
                    ELSE 'L'
                END AS result,
                CASE
                    WHEN home_goals_ft > away_goals_ft THEN 3
                    WHEN home_goals_ft = away_goals_ft THEN 1
                    ELSE 0
                END AS points
            FROM fact_match
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND (:matchday IS NULL OR matchday <= :matchday)
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL

            UNION ALL

            SELECT
                league_shortcut,
                season_start_year,
                away_team_id AS team_id,
                away_goals_ft AS goals_for,
                home_goals_ft AS goals_against,
                CASE
                    WHEN away_goals_ft > home_goals_ft THEN 'W'
                    WHEN away_goals_ft = home_goals_ft THEN 'D'
                    ELSE 'L'
                END AS result,
                CASE
                    WHEN away_goals_ft > home_goals_ft THEN 3
                    WHEN away_goals_ft = home_goals_ft THEN 1
                    ELSE 0
                END AS points
            FROM fact_match
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND (:matchday IS NULL OR matchday <= :matchday)
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
        ),
        team_totals AS (
            SELECT
                league_shortcut,
                season_start_year,
                team_id,
                COUNT(*) AS played,
                COUNT(*) FILTER (WHERE result = 'W') AS wins,
                COUNT(*) FILTER (WHERE result = 'D') AS draws,
                COUNT(*) FILTER (WHERE result = 'L') AS losses,
                SUM(goals_for) AS goals_for,
                SUM(goals_against) AS goals_against,
                SUM(points) AS calculated_points
            FROM team_match_results
            GROUP BY league_shortcut, season_start_year, team_id
        ),
        official_totals AS (
            SELECT
                league_shortcut,
                season_start_year,
                team_id,
                official_points,
                COALESCE(official_goal_difference, 0)
                    AS official_goal_difference,
                COALESCE(official_goals_for, 0) AS official_goals_for
            FROM table_validation
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
        )
        SELECT
            v.league_shortcut,
            v.season_start_year,
            CONCAT(
                UPPER(v.league_shortcut), ' ',
                v.season_start_year, '/',
                RIGHT((v.season_start_year + 1)::text, 2)
            ) AS scope_label,
            t.team_id,
            t.team_name,
            COALESCE(x.played, 0) AS played,
            COALESCE(x.wins, 0) AS wins,
            COALESCE(x.draws, 0) AS draws,
            COALESCE(x.losses, 0) AS losses,
            COALESCE(x.goals_for, 0) AS goals_for,
            COALESCE(x.goals_against, 0) AS goals_against,
            COALESCE(x.goals_for, 0) -
                COALESCE(x.goals_against, 0) AS goal_difference,
            COALESCE(x.calculated_points, 0) AS calculated_points,
            v.official_points,
            ROUND(
                COALESCE(x.goals_for, 0)::numeric /
                NULLIF(x.played, 0), 2
            ) AS goals_for_per_match,
            ROUND(
                COALESCE(x.goals_against, 0)::numeric /
                NULLIF(x.played, 0), 2
            ) AS goals_against_per_match
        FROM official_totals v
        JOIN dim_team t ON t.team_id = v.team_id
        LEFT JOIN team_totals x
            ON x.team_id = t.team_id
            AND x.league_shortcut = v.league_shortcut
            AND x.season_start_year = v.season_start_year
        ORDER BY
            v.official_points DESC,
            v.official_goal_difference DESC,
            v.official_goals_for DESC,
            t.team_name
    """, {"league": league, "season": season, "matchday": matchday})
    if (league is not None and season is not None) or performance.empty:
        return performance

    group_columns = ["team_id", "team_name"]
    if "short_name" in performance.columns:
        group_columns.append("short_name")
    pooled = performance.groupby(group_columns, as_index=False).agg({
        "played": "sum",
        "wins": "sum",
        "draws": "sum",
        "losses": "sum",
        "goals_for": "sum",
        "goals_against": "sum",
        "goal_difference": "sum",
        "calculated_points": "sum",
        "official_points": "sum",
    })
    pooled["league_shortcut"] = (
        performance["league_shortcut"].iloc[0]
        if performance["league_shortcut"].nunique() == 1
        else "all"
    )
    pooled["season_start_year"] = (
        performance["season_start_year"].iloc[0]
        if performance["season_start_year"].nunique() == 1 else None
    )
    pooled["scope_label"] = (
        "ALL SELECTED SEASONS" if season is None
        else f"ALL SELECTED LEAGUES · {season}/{str(season + 1)[-2:]}"
    )
    pooled["official_points"] = pooled["calculated_points"]
    pooled["goals_for_per_match"] = (
        pooled["goals_for"] / pooled["played"].replace(0, pd.NA)
    ).round(2)
    pooled["goals_against_per_match"] = (
        pooled["goals_against"] / pooled["played"].replace(0, pd.NA)
    ).round(2)
    return pooled.sort_values(
        ["calculated_points", "goal_difference", "goals_for", "team_name"],
        ascending=[False, False, False, True],
    ).reset_index(drop=True)


def get_team_home_away(league, season, team_id, matchday=None):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        WITH venue_results AS (
            SELECT
                home_team_id AS team_id,
                'Home' AS venue,
                home_goals_ft AS goals_for,
                away_goals_ft AS goals_against
            FROM fact_match
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND (:matchday IS NULL OR matchday <= :matchday)
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL

            UNION ALL

            SELECT
                away_team_id AS team_id,
                'Away' AS venue,
                away_goals_ft AS goals_for,
                home_goals_ft AS goals_against
            FROM fact_match
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND (:matchday IS NULL OR matchday <= :matchday)
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
        )
        SELECT
            venue,
            COUNT(*) AS played,
            COUNT(*) FILTER (
                WHERE goals_for > goals_against
            ) AS wins,
            COUNT(*) FILTER (
                WHERE goals_for = goals_against
            ) AS draws,
            COUNT(*) FILTER (
                WHERE goals_for < goals_against
            ) AS losses,
            SUM(goals_for) AS goals_for,
            SUM(goals_against) AS goals_against,
            SUM(
                CASE
                    WHEN goals_for > goals_against THEN 3
                    WHEN goals_for = goals_against THEN 1
                    ELSE 0
                END
            ) AS points
        FROM venue_results
        WHERE team_id = :team_id
        GROUP BY venue
        ORDER BY CASE WHEN venue = 'Home' THEN 1 ELSE 2 END
    """, {
        "league": league,
        "season": season,
        "team_id": team_id,
        "matchday": matchday,
    })


def get_team_matchday_progress(league, season, team_id, matchday=None):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        WITH team_fixtures AS (
            SELECT
                matchday,
                CASE
                    WHEN home_goals_ft > away_goals_ft THEN 3
                    WHEN home_goals_ft = away_goals_ft THEN 1
                    ELSE 0
                END AS points
            FROM fact_match
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND (:matchday IS NULL OR matchday <= :matchday)
              AND home_team_id = :team_id
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL

            UNION ALL

            SELECT
                matchday,
                CASE
                    WHEN away_goals_ft > home_goals_ft THEN 3
                    WHEN away_goals_ft = home_goals_ft THEN 1
                    ELSE 0
                END AS points
            FROM fact_match
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND (:matchday IS NULL OR matchday <= :matchday)
              AND away_team_id = :team_id
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
        ),
        matchday_totals AS (
            SELECT
                matchday,
                SUM(points) AS matchday_points
            FROM team_fixtures
            GROUP BY matchday
        )
        SELECT
            matchday,
            matchday_points,
            SUM(matchday_points) OVER (
                ORDER BY matchday
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) AS cumulative_points
        FROM matchday_totals
        ORDER BY matchday
    """, {
        "league": league,
        "season": season,
        "team_id": team_id,
        "matchday": matchday,
    })

# ============================================================
# MATCH CENTRE QUERIES
# ============================================================

def get_match_centre_matchdays(league, season):
    return read_query("""
        SELECT DISTINCT matchday
        FROM fact_match
        WHERE league_shortcut = :league
          AND season_start_year = :season
          AND is_finished = TRUE
          AND home_goals_ft IS NOT NULL
          AND away_goals_ft IS NOT NULL
        ORDER BY matchday
    """, {"league": league, "season": season})


def get_match_centre_teams(league, season):
    return read_query("""
        SELECT t.team_id, t.team_name
        FROM table_validation v
        JOIN dim_team t ON t.team_id = v.team_id
        WHERE v.league_shortcut = :league
          AND v.season_start_year = :season
        ORDER BY t.team_name
    """, {"league": league, "season": season})


def get_match_centre_metrics(league, season, matchday=None, team_id=None):
    return read_query("""
        SELECT
            COUNT(*) AS matches,
            COALESCE(SUM(m.home_goals_ft + m.away_goals_ft), 0) AS goals,
            COALESCE(
                ROUND(
                    AVG(m.home_goals_ft + m.away_goals_ft)::numeric, 2
                ), 0
            ) AS goals_per_match,
            COUNT(*) FILTER (
                WHERE m.home_goals_ft > m.away_goals_ft
            ) AS home_wins,
            COUNT(*) FILTER (
                WHERE m.home_goals_ft = m.away_goals_ft
            ) AS draws,
            COUNT(*) FILTER (
                WHERE m.home_goals_ft < m.away_goals_ft
            ) AS away_wins,
            COALESCE(
                ROUND(
                    100.0 * COUNT(*) FILTER (
                        WHERE m.home_goals_ft > m.away_goals_ft
                    ) / NULLIF(COUNT(*), 0), 1
                ), 0
            ) AS home_win_pct
        FROM fact_match m
        WHERE m.league_shortcut = :league
          AND m.season_start_year = :season
          AND m.is_finished = TRUE
          AND m.home_goals_ft IS NOT NULL
          AND m.away_goals_ft IS NOT NULL
          AND (:matchday IS NULL OR m.matchday = :matchday)
          AND (
              :team_id IS NULL
              OR m.home_team_id = :team_id
              OR m.away_team_id = :team_id
          )
    """, {
        "league": league,
        "season": season,
        "matchday": matchday,
        "team_id": team_id,
    }).iloc[0]


def get_match_centre_matches(league, season, matchday=None, team_id=None):
    return read_query("""
        SELECT
            m.match_id,
            m.kickoff_utc,
            m.matchday,
            h.team_name AS home_team,
            a.team_name AS away_team,
            m.home_goals_ft AS home_goals,
            m.away_goals_ft AS away_goals,
            CASE
                WHEN m.home_goals_ft > m.away_goals_ft THEN 'HOME WIN'
                WHEN m.home_goals_ft < m.away_goals_ft THEN 'AWAY WIN'
                ELSE 'DRAW'
            END AS result,
            COALESCE(v.stadium, 'Venue not recorded') AS stadium,
            COALESCE(v.city, '') AS city
        FROM fact_match m
        JOIN dim_team h ON h.team_id = m.home_team_id
        JOIN dim_team a ON a.team_id = m.away_team_id
        LEFT JOIN dim_venue v ON v.venue_id = m.venue_id
        WHERE m.league_shortcut = :league
          AND m.season_start_year = :season
          AND m.is_finished = TRUE
          AND m.home_goals_ft IS NOT NULL
          AND m.away_goals_ft IS NOT NULL
          AND (:matchday IS NULL OR m.matchday = :matchday)
          AND (
              :team_id IS NULL
              OR m.home_team_id = :team_id
              OR m.away_team_id = :team_id
          )
        ORDER BY m.kickoff_utc DESC, m.match_id DESC
    """, {
        "league": league,
        "season": season,
        "matchday": matchday,
        "team_id": team_id,
    })


def get_match_goal_timeline(match_id):
    return read_query("""
        SELECT
            g.goal_id,
            g.minute,
            g.scorer_name,
            g.scoring_team_id,
            scoring_team.team_name AS scoring_team,
            CASE
                WHEN g.scoring_team_id = m.home_team_id THEN 'Home'
                WHEN g.scoring_team_id = m.away_team_id THEN 'Away'
                ELSE 'Unknown'
            END AS scoring_side,
            g.score_home_after,
            g.score_away_after,
            g.is_penalty,
            g.is_own_goal,
            g.is_overtime,
            g.comment
        FROM fact_goal g
        JOIN fact_match m ON m.match_id = g.match_id
        LEFT JOIN dim_team scoring_team
            ON scoring_team.team_id = g.scoring_team_id
        WHERE g.match_id = :match_id
        ORDER BY g.minute NULLS LAST, g.goal_id
    """, {"match_id": match_id})


def get_elo_rankings(league, season):
    league = _scope(league)
    season = _scope(season)
    return read_query("""
        WITH season_ratings AS (
            SELECT
                e.team_id,
                t.team_name,
                t.short_name,
                e.rating_after,
                f.match_id,
                f.kickoff_utc,
                f.matchday,
                ROW_NUMBER() OVER (
                    PARTITION BY e.team_id
                    ORDER BY f.kickoff_utc DESC, f.match_id DESC
                ) AS latest_record
            FROM elo_rating e
            INNER JOIN fact_match f
                ON e.match_id = f.match_id
            INNER JOIN dim_team t
                ON e.team_id = t.team_id
            WHERE (:league IS NULL OR f.league_shortcut = :league)
              AND (:season IS NULL OR f.season_start_year = :season)
              AND f.is_finished = TRUE
        ),
        latest_ratings AS (
            SELECT *
            FROM season_ratings
            WHERE latest_record = 1
        )
        SELECT
            RANK() OVER (ORDER BY rating_after DESC) AS ranking,
            team_id,
            team_name,
            short_name,
            ROUND(rating_after::numeric, 2) AS elo_rating,
            match_id AS latest_match_id,
            kickoff_utc AS latest_match_date,
            matchday AS latest_matchday
        FROM latest_ratings
        ORDER BY elo_rating DESC, team_name
    """, {
        "league": league,
        "season": season,
    })


def get_elo_history(league, season, team_id):
    return read_query("""
        SELECT
            f.match_id,
            f.matchday,
            f.kickoff_utc,
            e.rating_before,
            e.rating_after,
            CASE
                WHEN f.home_team_id = e.team_id
                THEN away.team_name
                ELSE home.team_name
            END AS opponent,
            CASE
                WHEN f.home_team_id = e.team_id
                THEN f.home_goals_ft
                ELSE f.away_goals_ft
            END AS goals_for,
            CASE
                WHEN f.home_team_id = e.team_id
                THEN f.away_goals_ft
                ELSE f.home_goals_ft
            END AS goals_against
        FROM elo_rating e
        INNER JOIN fact_match f
            ON e.match_id = f.match_id
        INNER JOIN dim_team home
            ON f.home_team_id = home.team_id
        INNER JOIN dim_team away
            ON f.away_team_id = away.team_id
        WHERE f.league_shortcut = :league
          AND f.season_start_year = :season
          AND f.is_finished = TRUE
          AND e.team_id = :team_id
        ORDER BY f.kickoff_utc, f.match_id
    """, {
        "league": league,
        "season": season,
        "team_id": team_id
    })



def get_simulation_snapshots(league, season):
    league = _scope(league)
    season = _scope(season)
    return read_query("""
        SELECT
            as_of_matchday,
            MAX(run_at) AS run_at,
            MAX(n_sims) AS n_sims,
            COUNT(DISTINCT team_id) AS team_count,
            COUNT(DISTINCT (league_shortcut, season_start_year))
                AS scenario_count
        FROM sim_results
        WHERE (:league IS NULL OR league_shortcut = :league)
          AND (:season IS NULL OR season_start_year = :season)
        GROUP BY as_of_matchday
        ORDER BY as_of_matchday
    """, {
        "league": league,
        "season": season
    })


def get_season_simulation(league, season, matchday=None):
    league = _scope(league)
    season = _scope(season)
    simulations = read_query("""
        WITH selected_snapshots AS (
            SELECT
                league_shortcut,
                season_start_year,
                MAX(as_of_matchday) AS as_of_matchday
            FROM sim_results
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND (:matchday IS NULL OR as_of_matchday <= :matchday)
            GROUP BY league_shortcut, season_start_year
        )
        SELECT
            s.league_shortcut,
            s.season_start_year,
            s.as_of_matchday,
            s.team_id,
            t.team_name,
            t.short_name,
            CONCAT(
                t.team_name, ' · ', UPPER(s.league_shortcut), ' ',
                s.season_start_year, '/',
                RIGHT((s.season_start_year + 1)::text, 2)
            ) AS scenario_label,
            s.expected_points,
            s.p_title,
            s.p_top4,
            s.p_relegation,
            s.n_sims,
            s.run_at
        FROM sim_results s
        INNER JOIN dim_team t
            ON s.team_id = t.team_id
        INNER JOIN selected_snapshots snapshot
            ON snapshot.league_shortcut = s.league_shortcut
            AND snapshot.season_start_year = s.season_start_year
            AND snapshot.as_of_matchday = s.as_of_matchday
        ORDER BY
            s.p_title DESC,
            s.expected_points DESC,
            s.league_shortcut,
            s.season_start_year,
            t.team_name
    """, {
        "league": league,
        "season": season,
        "matchday": matchday
    })
    if league is None or season is None:
        simulations = _pool_simulation_rows(simulations, ["team_id"])
    return simulations


def get_goal_overview(league, season, matchday=None, team_id=None):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        WITH match_scope AS (
            SELECT
                match_id,
                home_team_id,
                away_team_id,
                home_goals_ft,
                away_goals_ft
            FROM fact_match
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND (:matchday IS NULL OR matchday <= :matchday)
              AND (
                  :team_id IS NULL
                  OR home_team_id = :team_id
                  OR away_team_id = :team_id
              )
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
        ),
        goal_scope AS (
            SELECT g.*, m.home_team_id, m.away_team_id
            FROM fact_goal g
            INNER JOIN match_scope m ON m.match_id = g.match_id
        ),
        match_stats AS (
            SELECT
                COUNT(*) AS matches,
                COALESCE(SUM(home_goals_ft + away_goals_ft), 0)
                    AS total_goals,
                COALESCE(SUM(home_goals_ft), 0) AS home_goals,
                COALESCE(SUM(away_goals_ft), 0) AS away_goals
            FROM match_scope
        ),
        event_stats AS (
            SELECT
                COUNT(*) AS recorded_goal_events,
                COUNT(*) FILTER (
                    WHERE minute BETWEEN 1 AND 45
                ) AS first_half_goals,
                COUNT(*) FILTER (
                    WHERE minute > 45
                ) AS second_half_goals,
                COUNT(*) FILTER (
                    WHERE is_penalty = TRUE
                ) AS penalty_goals,
                COUNT(*) FILTER (
                    WHERE is_own_goal = TRUE
                ) AS own_goals,
                COUNT(*) FILTER (
                    WHERE is_overtime = TRUE
                ) AS source_flagged_goals,
                COUNT(*) FILTER (
                    WHERE scoring_team_id = home_team_id
                ) AS home_goal_events,
                COUNT(*) FILTER (
                    WHERE scoring_team_id = away_team_id
                ) AS away_goal_events,
                COUNT(*) FILTER (
                    WHERE scoring_team_id IS NULL
                       OR scoring_team_id NOT IN (
                            home_team_id, away_team_id
                       )
                ) AS unassigned_goal_events
            FROM goal_scope
        ),
        event_counts AS (
            SELECT
                m.match_id,
                m.home_goals_ft + m.away_goals_ft AS scoreboard_goals,
                COUNT(g.goal_id) AS recorded_goal_events
            FROM match_scope m
            LEFT JOIN fact_goal g ON g.match_id = m.match_id
            GROUP BY
                m.match_id,
                m.home_goals_ft,
                m.away_goals_ft
        ),
        event_quality AS (
            SELECT COUNT(*) FILTER (
                WHERE recorded_goal_events <> scoreboard_goals
            ) AS event_mismatch_matches
            FROM event_counts
        )
        SELECT
            m.matches,
            m.total_goals,
            ROUND(
                1.0 * m.total_goals /
                NULLIF(m.matches, 0), 2
            ) AS goals_per_match,
            e.recorded_goal_events,
            e.first_half_goals,
            e.second_half_goals,
            e.penalty_goals,
            e.own_goals,
            e.source_flagged_goals,
            m.home_goals,
            m.away_goals,
            e.home_goal_events,
            e.away_goal_events,
            e.unassigned_goal_events,
            q.event_mismatch_matches
        FROM match_stats m
        CROSS JOIN event_stats e
        CROSS JOIN event_quality q
    """, {
        "league": league,
        "season": season,
        "matchday": matchday,
        "team_id": team_id,
    })


def get_goal_timing(league, season, matchday=None, team_id=None):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        SELECT
            CASE
                WHEN minute BETWEEN 1 AND 15 THEN '01-15'
                WHEN minute BETWEEN 16 AND 30 THEN '16-30'
                WHEN minute BETWEEN 31 AND 45 THEN '31-45'
                WHEN minute BETWEEN 46 AND 60 THEN '46-60'
                WHEN minute BETWEEN 61 AND 75 THEN '61-75'
                WHEN minute BETWEEN 76 AND 90 THEN '76-90'
                WHEN minute > 90 THEN '90+'
                ELSE 'Unknown'
            END AS time_period,
            COUNT(*) AS goals
        FROM fact_goal g
        INNER JOIN fact_match m ON m.match_id = g.match_id
        WHERE (:league IS NULL OR m.league_shortcut = :league)
          AND (:season IS NULL OR m.season_start_year = :season)
          AND (:matchday IS NULL OR m.matchday <= :matchday)
          AND (
              :team_id IS NULL
              OR m.home_team_id = :team_id
              OR m.away_team_id = :team_id
          )
          AND m.is_finished = TRUE
        GROUP BY 1
        ORDER BY MIN(minute)
    """, {
        "league": league,
        "season": season,
        "matchday": matchday,
        "team_id": team_id,
    })


def get_top_scorers(league, season, matchday=None, team_id=None):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        SELECT
            COALESCE(NULLIF(TRIM(g.scorer_name), ''), 'Unknown scorer')
                AS scorer_name,
            t.team_name,
            COUNT(*) AS goals,
            COUNT(*) FILTER (WHERE g.is_penalty = TRUE) AS penalties,
            COUNT(*) FILTER (WHERE g.is_own_goal = TRUE) AS own_goals
        FROM fact_goal g
        INNER JOIN fact_match m ON m.match_id = g.match_id
        LEFT JOIN dim_team t ON t.team_id = g.scoring_team_id
        WHERE (:league IS NULL OR m.league_shortcut = :league)
          AND (:season IS NULL OR m.season_start_year = :season)
          AND (:matchday IS NULL OR m.matchday <= :matchday)
          AND (
              :team_id IS NULL
              OR m.home_team_id = :team_id
              OR m.away_team_id = :team_id
          )
          AND m.is_finished = TRUE
          AND g.scorer_name IS NOT NULL
          AND TRIM(g.scorer_name) <> ''
          AND COALESCE(g.is_own_goal, FALSE) = FALSE
        GROUP BY
            COALESCE(NULLIF(TRIM(g.scorer_name), ''), 'Unknown scorer'),
            t.team_name
        ORDER BY goals DESC, scorer_name
        LIMIT 15
    """, {
        "league": league,
        "season": season,
        "matchday": matchday,
        "team_id": team_id,
    })


def get_team_goal_stats(league, season, matchday=None, team_id=None):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        WITH team_matches AS (
            SELECT
                home_team_id AS team_id,
                home_goals_ft AS goals_for,
                away_goals_ft AS goals_against
            FROM fact_match
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND (:matchday IS NULL OR matchday <= :matchday)
              AND is_finished = TRUE

            UNION ALL

            SELECT
                away_team_id AS team_id,
                away_goals_ft AS goals_for,
                home_goals_ft AS goals_against
            FROM fact_match
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND (:matchday IS NULL OR matchday <= :matchday)
              AND is_finished = TRUE
        )
        SELECT
            t.team_name,
            COALESCE(SUM(tm.goals_for), 0) AS goals_scored,
            COALESCE(SUM(tm.goals_against), 0) AS goals_conceded,
            COUNT(tm.team_id) AS matches_played,
            ROUND(
                COALESCE(SUM(tm.goals_for), 0)::numeric /
                NULLIF(COUNT(tm.team_id), 0), 2
            ) AS scoring_rate
        FROM dim_team t
        INNER JOIN team_matches tm ON tm.team_id = t.team_id
        WHERE (:team_id IS NULL OR t.team_id = :team_id)
        GROUP BY t.team_id, t.team_name
        ORDER BY goals_scored DESC, t.team_name
    """, {
        "league": league,
        "season": season,
        "matchday": matchday,
        "team_id": team_id,
    })


def get_goal_records(league, season, matchday=None, team_id=None):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        SELECT
            m.matchday,
            m.kickoff_utc,
            g.minute,
            g.scorer_name,
            COALESCE(t.team_name, 'Unknown team') AS scoring_team,
            h.team_name AS home_team,
            a.team_name AS away_team,
            m.home_goals_ft,
            m.away_goals_ft,
            g.score_home_after,
            g.score_away_after,
            COALESCE(g.is_penalty, FALSE) AS is_penalty,
            COALESCE(g.is_own_goal, FALSE) AS is_own_goal,
            COALESCE(g.is_overtime, FALSE) AS is_overtime
        FROM fact_goal g
        INNER JOIN fact_match m ON m.match_id = g.match_id
        LEFT JOIN dim_team t ON t.team_id = g.scoring_team_id
        INNER JOIN dim_team h ON h.team_id = m.home_team_id
        INNER JOIN dim_team a ON a.team_id = m.away_team_id
        WHERE (:league IS NULL OR m.league_shortcut = :league)
          AND (:season IS NULL OR m.season_start_year = :season)
          AND (:matchday IS NULL OR m.matchday <= :matchday)
          AND (
              :team_id IS NULL
              OR m.home_team_id = :team_id
              OR m.away_team_id = :team_id
          )
          AND m.is_finished = TRUE
        ORDER BY m.kickoff_utc DESC, g.minute DESC NULLS LAST, g.goal_id DESC
    """, {
        "league": league,
        "season": season,
        "matchday": matchday,
        "team_id": team_id,
    })


# ============================================================
# MODEL & DATA QUALITY
# ============================================================

def get_dq_summary():
    return read_query("""
        WITH latest_run AS (
            SELECT run_id, MAX(checked_at) AS checked_at
            FROM dq_results
            GROUP BY run_id
            ORDER BY MAX(checked_at) DESC
            LIMIT 1
        )
        SELECT
            COUNT(d.check_id) AS latest_checks,
            COUNT(d.check_id) FILTER (WHERE d.passed = TRUE) AS passed,
            COUNT(d.check_id) FILTER (WHERE d.passed = FALSE) AS failed,
            COUNT(d.check_id) FILTER (
                WHERE d.severity ILIKE 'ERROR'
                  AND d.passed = FALSE
            ) AS error_checks,
            COUNT(d.check_id) FILTER (
                WHERE d.severity ILIKE 'WARN'
                  AND d.passed = FALSE
            ) AS warning_checks,
            (SELECT COUNT(DISTINCT run_id) FROM dq_results) AS total_runs,
            MAX(d.checked_at) AS last_checked
        FROM latest_run r
        LEFT JOIN dq_results d ON d.run_id = r.run_id
    """)


def get_latest_dq_results():
    return read_query("""
        WITH latest_run AS (
            SELECT run_id
            FROM dq_results
            GROUP BY run_id
            ORDER BY MAX(checked_at) DESC
            LIMIT 1
        )
        SELECT
            rule_name,
            table_name,
            severity,
            passed,
            failed_rows,
            checked_at
        FROM dq_results
        WHERE run_id = (SELECT run_id FROM latest_run)
        ORDER BY
            CASE
                WHEN passed = FALSE THEN 0
                WHEN severity ILIKE 'ERROR' THEN 1
                WHEN severity ILIKE 'WARN' THEN 2
                ELSE 3
            END,
            rule_name
    """)


def get_etl_summary():
    return read_query("""
        WITH etl_runs AS (
            SELECT *
            FROM etl_run_log
            WHERE pipeline_step IS DISTINCT FROM 'data_quality_checks'
        )
        SELECT
            COUNT(*) AS total_runs,
            COUNT(*) FILTER (
                WHERE UPPER(status) = 'SUCCESS'
            ) AS successful_runs,
            COUNT(*) FILTER (
                WHERE UPPER(status) <> 'SUCCESS'
            ) AS unsuccessful_runs,
            (
                SELECT status
                FROM etl_runs
                ORDER BY started_at DESC
                LIMIT 1
            ) AS latest_status,
            (
                SELECT pipeline_step
                FROM etl_runs
                ORDER BY started_at DESC
                LIMIT 1
            ) AS latest_step,
            (
                SELECT started_at
                FROM etl_runs
                ORDER BY started_at DESC
                LIMIT 1
            ) AS latest_started,
            MAX(finished_at) AS last_finished
        FROM etl_runs
    """)


def get_etl_history():
    return read_query("""
        SELECT
            pipeline_step,
            status,
            rows_extracted,
            rows_loaded,
            started_at,
            finished_at,
            error_message
        FROM etl_run_log
        WHERE pipeline_step IS DISTINCT FROM 'data_quality_checks'
        ORDER BY started_at DESC
        LIMIT 25
    """)


def get_data_inventory():
    return read_query("""
        SELECT 'fact_match' AS table_name, COUNT(*) AS records FROM fact_match
        UNION ALL SELECT 'fact_goal', COUNT(*) FROM fact_goal
        UNION ALL SELECT 'dim_team', COUNT(*) FROM dim_team
        UNION ALL SELECT 'dim_league', COUNT(*) FROM dim_league
        UNION ALL SELECT 'dim_venue', COUNT(*) FROM dim_venue
        UNION ALL SELECT 'elo_rating', COUNT(*) FROM elo_rating
        UNION ALL SELECT 'sim_results', COUNT(*) FROM sim_results
        UNION ALL SELECT 'table_validation', COUNT(*) FROM table_validation
        UNION ALL SELECT 'dq_results', COUNT(*) FROM dq_results
        UNION ALL SELECT 'etl_run_log', COUNT(*) FROM etl_run_log
        UNION ALL SELECT 'rejected_goal', COUNT(*) FROM rejected_goal
        ORDER BY records DESC
    """)


def get_rejected_goal_records():
    return read_query("""
        SELECT
            goal_id,
            match_id,
            source_file,
            reason,
            raw_goal
        FROM rejected_goal
        ORDER BY match_id, goal_id
    """)


def get_standings_quality(league, season):
    league = _scope(league)
    season = _scope(season)
    return read_query("""
        SELECT
            COUNT(*) AS teams_checked,
            COUNT(*) FILTER (
                WHERE points_diff = 0
            ) AS points_matched,
            COUNT(*) FILTER (
                WHERE points_diff <> 0
            ) AS points_mismatched,
            COUNT(*) FILTER (
                WHERE points_diff = 0
                  AND official_goals_for = computed_goals_for
                  AND official_goals_against = computed_goals_against
                  AND official_won = computed_won
                  AND official_draw = computed_draw
                  AND official_lost = computed_lost
            ) AS fully_reconciled,
            MAX(ABS(points_diff)) AS max_points_difference
        FROM table_validation
        WHERE (:league IS NULL OR league_shortcut = :league)
          AND (:season IS NULL OR season_start_year = :season)
    """, {"league": league, "season": season})


def get_standings_quality_issues(league, season):
    league = _scope(league)
    season = _scope(season)
    return read_query("""
        SELECT
            t.team_name,
            v.official_points,
            v.computed_points,
            v.points_diff,
            v.official_goals_for,
            v.computed_goals_for,
            v.official_goals_against,
            v.computed_goals_against,
            v.official_won,
            v.computed_won,
            v.official_draw,
            v.computed_draw,
            v.official_lost,
            v.computed_lost,
            v.standings_source
        FROM table_validation v
        INNER JOIN dim_team t ON t.team_id = v.team_id
        WHERE (:league IS NULL OR v.league_shortcut = :league)
          AND (:season IS NULL OR v.season_start_year = :season)
          AND (
              v.points_diff <> 0
              OR v.official_goals_for IS DISTINCT FROM v.computed_goals_for
              OR v.official_goals_against IS DISTINCT FROM v.computed_goals_against
              OR v.official_won IS DISTINCT FROM v.computed_won
              OR v.official_draw IS DISTINCT FROM v.computed_draw
              OR v.official_lost IS DISTINCT FROM v.computed_lost
          )
        ORDER BY ABS(v.points_diff) DESC, t.team_name
    """, {"league": league, "season": season})


# ============================================================
# 01 TIME MACHINE TABLE
# ============================================================

def get_available_matchdays(league, season):
    league = _scope(league)
    season = _scope(season)
    return read_query("""
        SELECT DISTINCT matchday
        FROM fact_match
        WHERE (:league IS NULL OR league_shortcut = :league)
          AND (:season IS NULL OR season_start_year = :season)
          AND is_finished = TRUE
          AND home_goals_ft IS NOT NULL
          AND away_goals_ft IS NOT NULL
        ORDER BY matchday
    """, {"league": league, "season": season})


def get_time_machine_standings(league, season, matchday):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    standings = read_query("""
        WITH team_results AS (
            SELECT
                league_shortcut,
                season_start_year,
                home_team_id AS team_id,
                home_goals_ft AS goals_for,
                away_goals_ft AS goals_against,
                CASE
                    WHEN home_goals_ft > away_goals_ft THEN 3
                    WHEN home_goals_ft = away_goals_ft THEN 1
                    ELSE 0
                END AS points,
                CASE WHEN home_goals_ft > away_goals_ft THEN 1 ELSE 0 END AS won,
                CASE WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END AS drawn,
                CASE WHEN home_goals_ft < away_goals_ft THEN 1 ELSE 0 END AS lost
            FROM fact_match
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND (:matchday IS NULL OR matchday <= :matchday)
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL

            UNION ALL

            SELECT
                league_shortcut,
                season_start_year,
                away_team_id AS team_id,
                away_goals_ft AS goals_for,
                home_goals_ft AS goals_against,
                CASE
                    WHEN away_goals_ft > home_goals_ft THEN 3
                    WHEN away_goals_ft = home_goals_ft THEN 1
                    ELSE 0
                END AS points,
                CASE WHEN away_goals_ft > home_goals_ft THEN 1 ELSE 0 END AS won,
                CASE WHEN away_goals_ft = home_goals_ft THEN 1 ELSE 0 END AS drawn,
                CASE WHEN away_goals_ft < home_goals_ft THEN 1 ELSE 0 END AS lost
            FROM fact_match
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND (:matchday IS NULL OR matchday <= :matchday)
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
        ),
        totals AS (
            SELECT
                league_shortcut,
                season_start_year,
                team_id,
                COUNT(*) AS played,
                SUM(won) AS won,
                SUM(drawn) AS drawn,
                SUM(lost) AS lost,
                SUM(goals_for) AS goals_for,
                SUM(goals_against) AS goals_against,
                SUM(goals_for) - SUM(goals_against) AS goal_difference,
                SUM(points) AS points
            FROM team_results
            GROUP BY league_shortcut, season_start_year, team_id
        ),
        scope_teams AS (
            SELECT league_shortcut, season_start_year, team_id
            FROM table_validation
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
        ),
        season_table AS (
            SELECT
                s.league_shortcut,
                s.season_start_year,
                s.team_id,
                d.team_name,
                d.short_name,
                COALESCE(t.played, 0) AS played,
                COALESCE(t.won, 0) AS won,
                COALESCE(t.drawn, 0) AS drawn,
                COALESCE(t.lost, 0) AS lost,
                COALESCE(t.goals_for, 0) AS goals_for,
                COALESCE(t.goals_against, 0) AS goals_against,
                COALESCE(t.goal_difference, 0) AS goal_difference,
                COALESCE(t.points, 0) AS points
            FROM scope_teams s
            JOIN dim_team d ON d.team_id = s.team_id
            LEFT JOIN totals t
                ON t.league_shortcut = s.league_shortcut
                AND t.season_start_year = s.season_start_year
                AND t.team_id = s.team_id
        )
        SELECT
            ROW_NUMBER() OVER (
                PARTITION BY s.league_shortcut, s.season_start_year
                ORDER BY
                    s.points DESC,
                    s.goal_difference DESC,
                    s.goals_for DESC,
                    s.team_name
            ) AS position,
            s.league_shortcut,
            s.season_start_year,
            s.team_id,
            s.team_name AS team,
            s.short_name,
            s.played,
            s.won,
            s.drawn,
            s.lost,
            s.goals_for,
            s.goals_against,
            s.goal_difference,
            s.points
        FROM season_table s
        ORDER BY s.league_shortcut, s.season_start_year, position
    """, {
        "league": league,
        "season": season,
        "matchday": matchday,
    })
    if league is None or season is None:
        standings = _pool_team_totals(standings)
    return standings


def get_points_progression(league, season, matchday=None):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    progression = read_query("""
        WITH team_matchdays AS (
            SELECT
                league_shortcut,
                season_start_year,
                matchday,
                home_team_id AS team_id,
                CASE
                    WHEN home_goals_ft > away_goals_ft THEN 3
                    WHEN home_goals_ft = away_goals_ft THEN 1
                    ELSE 0
                END AS points
            FROM fact_match
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND (:matchday IS NULL OR matchday <= :matchday)
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL

            UNION ALL

            SELECT
                league_shortcut,
                season_start_year,
                matchday,
                away_team_id AS team_id,
                CASE
                    WHEN away_goals_ft > home_goals_ft THEN 3
                    WHEN away_goals_ft = home_goals_ft THEN 1
                    ELSE 0
                END AS points
            FROM fact_match
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND (:matchday IS NULL OR matchday <= :matchday)
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
        ),
        matchday_totals AS (
            SELECT
                league_shortcut,
                season_start_year,
                matchday,
                team_id,
                SUM(points) AS matchday_points
            FROM team_matchdays
            GROUP BY league_shortcut, season_start_year, matchday, team_id
        ),
        season_cumulative AS (
            SELECT
                league_shortcut,
                season_start_year,
                matchday,
                team_id,
                matchday_points,
                SUM(matchday_points) OVER (
                    PARTITION BY league_shortcut, season_start_year, team_id
                    ORDER BY matchday
                    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                ) AS cumulative_points
            FROM matchday_totals
        )
        SELECT
            sc.league_shortcut,
            sc.season_start_year,
            sc.matchday,
            sc.team_id,
            t.team_name,
            sc.matchday_points,
            sc.cumulative_points
        FROM season_cumulative sc
        JOIN dim_team t ON t.team_id = sc.team_id
        ORDER BY sc.league_shortcut, sc.season_start_year,
                 sc.matchday, t.team_name
    """, {
        "league": league,
        "season": season,
        "matchday": matchday,
    })
    if (league is None or season is None) and not progression.empty:
        pooled_league = (
            progression["league_shortcut"].iloc[0]
            if progression["league_shortcut"].nunique() == 1 else "all"
        )
        pooled_season = (
            progression["season_start_year"].iloc[0]
            if progression["season_start_year"].nunique() == 1 else None
        )
        progression = progression.groupby(
            ["team_id", "team_name", "matchday"], as_index=False
        ).agg({
            "matchday_points": "sum",
            "league_shortcut": "first",
            "season_start_year": "first",
        })
        progression["cumulative_points"] = (
            progression.sort_values(["team_id", "matchday"])
            .groupby("team_id")["matchday_points"]
            .cumsum()
        )
        progression["league_shortcut"] = pooled_league
        progression["season_start_year"] = pooled_season
    return progression


def get_matchday_goal_totals(league, season, matchday=None, team_id=None):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        SELECT
            matchday,
            SUM(home_goals_ft + away_goals_ft) AS goals,
            COUNT(*) AS matches
        FROM fact_match
        WHERE (:league IS NULL OR league_shortcut = :league)
          AND (:season IS NULL OR season_start_year = :season)
          AND (:matchday IS NULL OR matchday <= :matchday)
          AND (
              :team_id IS NULL
              OR home_team_id = :team_id
              OR away_team_id = :team_id
          )
          AND is_finished = TRUE
          AND home_goals_ft IS NOT NULL
          AND away_goals_ft IS NOT NULL
        GROUP BY matchday
        ORDER BY matchday
    """, {
        "league": league,
        "season": season,
        "matchday": matchday,
        "team_id": team_id,
    })


# ============================================================
# 02 TEAM PROFILE
# ============================================================

def get_all_teams():
    return read_query("""
        SELECT team_id, team_name, short_name
        FROM dim_team
        ORDER BY team_name
    """)


def get_team_latest_elo(team_id, league=None, season=None, matchday=None):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        SELECT
            e.rating_after,
            f.kickoff_utc,
            f.league_shortcut,
            f.season_start_year,
            t.team_name
        FROM elo_rating e
        JOIN fact_match f ON f.match_id = e.match_id
        JOIN dim_team t ON t.team_id = e.team_id
        WHERE e.team_id = :team_id
          AND (:league IS NULL OR f.league_shortcut = :league)
          AND (:season IS NULL OR f.season_start_year = :season)
          AND (:matchday IS NULL OR f.matchday <= :matchday)
        ORDER BY f.kickoff_utc DESC, f.match_id DESC
        LIMIT 1
    """, {
        "team_id": team_id,
        "league": league,
        "season": season,
        "matchday": matchday,
    })


def get_team_elo_history_all(team_id, league=None, season=None, matchday=None):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        SELECT
            f.kickoff_utc,
            f.season_start_year,
            f.league_shortcut,
            e.rating_before,
            e.rating_after,
            t.team_name AS opponent,
            CASE WHEN f.home_team_id = e.team_id THEN 'H' ELSE 'A' END AS venue
        FROM elo_rating e
        JOIN fact_match f ON f.match_id = e.match_id
        JOIN dim_team t ON t.team_id = CASE
            WHEN f.home_team_id = e.team_id THEN f.away_team_id
            ELSE f.home_team_id
        END
        WHERE e.team_id = :team_id
          AND (:league IS NULL OR f.league_shortcut = :league)
          AND (:season IS NULL OR f.season_start_year = :season)
          AND (:matchday IS NULL OR f.matchday <= :matchday)
        ORDER BY f.kickoff_utc, f.match_id
    """, {
        "team_id": team_id,
        "league": league,
        "season": season,
        "matchday": matchday,
    })


def get_team_last_matches(
    team_id, limit=10, league=None, season=None, matchday=None
):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        WITH results AS (
            SELECT
                m.match_id,
                m.kickoff_utc,
                m.league_shortcut,
                m.season_start_year,
                m.matchday,
                'H' AS venue,
                a.team_name AS opponent,
                m.home_goals_ft AS goals_for,
                m.away_goals_ft AS goals_against,
                CASE
                    WHEN m.home_goals_ft > m.away_goals_ft THEN 'W'
                    WHEN m.home_goals_ft = m.away_goals_ft THEN 'D'
                    ELSE 'L'
                END AS result
            FROM fact_match m
            JOIN dim_team a ON a.team_id = m.away_team_id
            WHERE m.home_team_id = :team_id
              AND (:league IS NULL OR m.league_shortcut = :league)
              AND (:season IS NULL OR m.season_start_year = :season)
              AND (:matchday IS NULL OR m.matchday <= :matchday)
              AND m.is_finished = TRUE
              AND m.home_goals_ft IS NOT NULL
              AND m.away_goals_ft IS NOT NULL

            UNION ALL

            SELECT
                m.match_id,
                m.kickoff_utc,
                m.league_shortcut,
                m.season_start_year,
                m.matchday,
                'A' AS venue,
                h.team_name AS opponent,
                m.away_goals_ft AS goals_for,
                m.home_goals_ft AS goals_against,
                CASE
                    WHEN m.away_goals_ft > m.home_goals_ft THEN 'W'
                    WHEN m.away_goals_ft = m.home_goals_ft THEN 'D'
                    ELSE 'L'
                END AS result
            FROM fact_match m
            JOIN dim_team h ON h.team_id = m.home_team_id
            WHERE m.away_team_id = :team_id
              AND (:league IS NULL OR m.league_shortcut = :league)
              AND (:season IS NULL OR m.season_start_year = :season)
              AND (:matchday IS NULL OR m.matchday <= :matchday)
              AND m.is_finished = TRUE
              AND m.home_goals_ft IS NOT NULL
              AND m.away_goals_ft IS NOT NULL
        )
        SELECT *
        FROM results
        ORDER BY kickoff_utc DESC, match_id DESC
        LIMIT :limit
    """, {
        "team_id": team_id,
        "limit": int(limit),
        "league": league,
        "season": season,
        "matchday": matchday,
    })


def get_team_career_wdl(team_id, league=None, season=None, matchday=None):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        WITH results AS (
            SELECT
                CASE
                    WHEN home_goals_ft > away_goals_ft THEN 'W'
                    WHEN home_goals_ft = away_goals_ft THEN 'D'
                    ELSE 'L'
                END AS result,
                home_goals_ft AS goals_for,
                away_goals_ft AS goals_against
            FROM fact_match
            WHERE home_team_id = :team_id
              AND (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND (:matchday IS NULL OR matchday <= :matchday)
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL

            UNION ALL

            SELECT
                CASE
                    WHEN away_goals_ft > home_goals_ft THEN 'W'
                    WHEN away_goals_ft = home_goals_ft THEN 'D'
                    ELSE 'L'
                END AS result,
                away_goals_ft AS goals_for,
                home_goals_ft AS goals_against
            FROM fact_match
            WHERE away_team_id = :team_id
              AND (:league IS NULL OR league_shortcut = :league)
              AND (:season IS NULL OR season_start_year = :season)
              AND (:matchday IS NULL OR matchday <= :matchday)
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
        )
        SELECT
            COUNT(*) AS played,
            COUNT(*) FILTER (WHERE result = 'W') AS wins,
            COUNT(*) FILTER (WHERE result = 'D') AS draws,
            COUNT(*) FILTER (WHERE result = 'L') AS losses,
            SUM(goals_for) AS goals_for,
            SUM(goals_against) AS goals_against,
            SUM(goals_for) - SUM(goals_against) AS goal_difference
        FROM results
    """, {
        "team_id": team_id,
        "league": league,
        "season": season,
        "matchday": matchday,
    }).iloc[0]


def get_longest_unbeaten_streak(
    team_id, league=None, season=None, matchday=None
):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        WITH team_matches AS (
            SELECT
                m.match_id,
                m.kickoff_utc,
                m.home_goals_ft AS goals_for,
                m.away_goals_ft AS goals_against,
                CASE
                    WHEN m.home_goals_ft > m.away_goals_ft THEN 'W'
                    WHEN m.home_goals_ft = m.away_goals_ft THEN 'D'
                    ELSE 'L'
                END AS result
            FROM fact_match m
            WHERE m.home_team_id = :team_id
              AND (:league IS NULL OR m.league_shortcut = :league)
              AND (:season IS NULL OR m.season_start_year = :season)
              AND (:matchday IS NULL OR m.matchday <= :matchday)
              AND m.is_finished = TRUE
              AND m.home_goals_ft IS NOT NULL
              AND m.away_goals_ft IS NOT NULL

            UNION ALL

            SELECT
                m.match_id,
                m.kickoff_utc,
                m.away_goals_ft AS goals_for,
                m.home_goals_ft AS goals_against,
                CASE
                    WHEN m.away_goals_ft > m.home_goals_ft THEN 'W'
                    WHEN m.away_goals_ft = m.home_goals_ft THEN 'D'
                    ELSE 'L'
                END AS result
            FROM fact_match m
            WHERE m.away_team_id = :team_id
              AND (:league IS NULL OR m.league_shortcut = :league)
              AND (:season IS NULL OR m.season_start_year = :season)
              AND (:matchday IS NULL OR m.matchday <= :matchday)
              AND m.is_finished = TRUE
              AND m.home_goals_ft IS NOT NULL
              AND m.away_goals_ft IS NOT NULL
        ),
        labelled AS (
            SELECT
                *,
                ROW_NUMBER() OVER (
                    ORDER BY kickoff_utc, match_id
                ) AS match_order,
                SUM(CASE WHEN result = 'L' THEN 1 ELSE 0 END) OVER (
                    ORDER BY kickoff_utc, match_id
                ) AS loss_group
            FROM team_matches
        ),
        unbeaten AS (
            SELECT *
            FROM labelled
            WHERE result <> 'L'
        ),
        islands AS (
            SELECT
                loss_group,
                COUNT(*) AS streak_length,
                MIN(kickoff_utc) AS streak_start,
                MAX(kickoff_utc) AS streak_end,
                COUNT(*) FILTER (WHERE result = 'W') AS wins,
                COUNT(*) FILTER (WHERE result = 'D') AS draws
            FROM unbeaten
            GROUP BY loss_group
        )
        , best AS (
            SELECT *
            FROM islands
            ORDER BY streak_length DESC, streak_end DESC
            LIMIT 1
        )
        SELECT
            COALESCE(best.streak_length, 0) AS longest_unbeaten,
            (SELECT COUNT(*) FROM team_matches) AS total_matches,
            (SELECT COUNT(*) FROM team_matches WHERE result = 'W') AS total_wins,
            (SELECT COUNT(*) FROM team_matches WHERE result = 'D') AS total_draws,
            (SELECT COUNT(*) FROM team_matches WHERE result = 'L') AS total_losses,
            best.streak_start,
            best.streak_end,
            best.wins AS streak_wins,
            best.draws AS streak_draws
        FROM (SELECT 1) AS one_row
        LEFT JOIN best ON TRUE
    """, {
        "team_id": team_id,
        "league": league,
        "season": season,
        "matchday": matchday,
    }).iloc[0]


# ============================================================
# 03 MATCH PREDICTOR
# ============================================================

def get_league_goal_average(
    league=None, season=None, matchday=None, team_id=None
):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        SELECT
            ROUND(AVG(home_goals_ft)::numeric, 4) AS home_goals_avg,
            ROUND(AVG(away_goals_ft)::numeric, 4) AS away_goals_avg,
            ROUND(AVG(home_goals_ft + away_goals_ft)::numeric, 4) AS total_goals_avg
        FROM fact_match
        WHERE is_finished = TRUE
          AND home_goals_ft IS NOT NULL
          AND away_goals_ft IS NOT NULL
          AND (:league IS NULL OR league_shortcut = :league)
          AND (:season IS NULL OR season_start_year = :season)
          AND (:matchday IS NULL OR matchday <= :matchday)
          AND (
              :team_id IS NULL
              OR home_team_id = :team_id
              OR away_team_id = :team_id
          )
    """, {
        "league": league,
        "season": season,
        "matchday": matchday,
        "team_id": team_id,
    }).iloc[0]


def get_head_to_head(
    home_team_id, away_team_id, limit=5, league=None, season=None,
    matchday=None,
):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        SELECT
            m.kickoff_utc,
            m.league_shortcut,
            m.season_start_year,
            m.home_team_id,
            m.away_team_id,
            h.team_name AS home_team,
            a.team_name AS away_team,
            m.home_goals_ft,
            m.away_goals_ft,
            CASE
                WHEN m.home_goals_ft > m.away_goals_ft THEN 'Home win'
                WHEN m.home_goals_ft < m.away_goals_ft THEN 'Away win'
                ELSE 'Draw'
            END AS result
        FROM fact_match m
        JOIN dim_team h ON h.team_id = m.home_team_id
        JOIN dim_team a ON a.team_id = m.away_team_id
        WHERE is_finished = TRUE
          AND (:league IS NULL OR league_shortcut = :league)
          AND (:season IS NULL OR season_start_year = :season)
          AND (:matchday IS NULL OR matchday <= :matchday)
          AND home_goals_ft IS NOT NULL
          AND away_goals_ft IS NOT NULL
          AND (
              (home_team_id = :home_team_id AND away_team_id = :away_team_id)
              OR (home_team_id = :away_team_id AND away_team_id = :home_team_id)
          )
        ORDER BY kickoff_utc DESC, match_id DESC
        LIMIT :limit
    """, {
        "home_team_id": home_team_id,
        "away_team_id": away_team_id,
        "limit": int(limit),
        "league": league,
        "season": season,
        "matchday": matchday,
    })


# ============================================================
# 04 TITLE & RELEGATION RACE
# ============================================================

def get_simulation_trajectory(league, season, matchday=None):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    trajectory = read_query("""
        SELECT
            s.as_of_matchday,
            s.league_shortcut,
            s.season_start_year,
            s.team_id,
            t.team_name,
            t.short_name,
            CONCAT(
                t.team_name, ' · ',
                UPPER(s.league_shortcut), ' ',
                s.season_start_year, '/',
                RIGHT((s.season_start_year + 1)::text, 2)
            ) AS team_label,
            AVG(s.expected_points) AS expected_points,
            AVG(s.p_title) AS p_title,
            AVG(s.p_top4) AS p_top4,
            AVG(s.p_relegation) AS p_relegation,
            SUM(s.n_sims) AS n_sims
        FROM sim_results s
        JOIN dim_team t ON t.team_id = s.team_id
        WHERE (:league IS NULL OR s.league_shortcut = :league)
          AND (:season IS NULL OR s.season_start_year = :season)
          AND (:matchday IS NULL OR s.as_of_matchday <= :matchday)
        GROUP BY
            s.as_of_matchday, s.league_shortcut, s.season_start_year,
            s.team_id, t.team_name, t.short_name
        ORDER BY as_of_matchday, s.league_shortcut,
                 s.season_start_year, team_name
    """, {
        "league": league,
        "season": season,
        "matchday": matchday,
    })
    if league is None or season is None:
        trajectory = _pool_simulation_rows(
            trajectory, ["team_id", "as_of_matchday"]
        )
        trajectory["team_label"] = trajectory["team_name"]
    return trajectory


# ============================================================
# 05 HOME ADVANTAGE LAB
# ============================================================

def get_home_advantage_by_season(
    league, season=None, matchday=None, team_id=None
):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    data = read_query("""
        SELECT
            season_start_year,
            COUNT(*) AS matches,
            COUNT(*) FILTER (
                WHERE home_goals_ft > away_goals_ft
            ) AS home_wins,
            COUNT(*) FILTER (
                WHERE home_goals_ft = away_goals_ft
            ) AS draws,
            COUNT(*) FILTER (
                WHERE home_goals_ft < away_goals_ft
            ) AS away_wins,
            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE home_goals_ft > away_goals_ft
                ) / COUNT(*), 2
            ) AS home_win_pct,
            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE home_goals_ft = away_goals_ft
                ) / COUNT(*), 2
            ) AS draw_pct,
            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE home_goals_ft < away_goals_ft
                ) / COUNT(*), 2
            ) AS away_win_pct,
            COUNT(*) FILTER (
                WHERE attendance = 0 OR attendance IS NULL
            ) AS empty_or_null_attendance,
            COUNT(*) FILTER (WHERE attendance > 0)
                AS reported_attendance_matches,
            SUM(attendance) FILTER (WHERE attendance > 0)
                AS reported_attendance_total,
            ROUND(AVG(attendance) FILTER (WHERE attendance > 0), 0)
                AS avg_attendance
        FROM fact_match
        WHERE (:league IS NULL OR league_shortcut = :league)
          AND (:season IS NULL OR season_start_year = :season)
          AND (:matchday IS NULL OR matchday <= :matchday)
          AND (
              :team_id IS NULL
              OR home_team_id = :team_id
              OR away_team_id = :team_id
          )
          AND is_finished = TRUE
          AND home_goals_ft IS NOT NULL
          AND away_goals_ft IS NOT NULL
        GROUP BY season_start_year
        ORDER BY season_start_year
    """, {
        "league": league,
        "season": season,
        "matchday": matchday,
        "team_id": team_id,
    })
    if (league is not None and season is not None) or data.empty:
        return data

    matches = int(data["matches"].sum())
    attendance_matches = int(data["reported_attendance_matches"].sum())
    pooled = {
        "season_start_year": (
            data["season_start_year"].iloc[0]
            if data["season_start_year"].nunique() == 1 else None
        ),
        "matches": matches,
        "home_win_pct": 100 * data["home_wins"].sum() / matches if matches else 0,
        "draw_pct": 100 * data["draws"].sum() / matches if matches else 0,
        "away_win_pct": 100 * data["away_wins"].sum() / matches if matches else 0,
        "home_wins": int(data["home_wins"].sum()),
        "draws": int(data["draws"].sum()),
        "away_wins": int(data["away_wins"].sum()),
        "empty_or_null_attendance": int(
            data["empty_or_null_attendance"].sum()
        ),
        "reported_attendance_matches": attendance_matches,
        "reported_attendance_total": int(
            data["reported_attendance_total"].fillna(0).sum()
        ),
        "avg_attendance": (
            data["reported_attendance_total"].fillna(0).sum()
            / attendance_matches
            if attendance_matches else pd.NA
        ),
    }
    return pd.DataFrame([pooled])


def get_covid_home_advantage_comparison(league, matchday=None, team_id=None):
    league = _scope(league)
    matchday = _matchday_scope(matchday)
    return read_query("""
        WITH scoped AS (
            SELECT
                season_start_year,
                COALESCE(attendance, 0) AS attendance,
                home_goals_ft,
                away_goals_ft
            FROM fact_match
            WHERE (:league IS NULL OR league_shortcut = :league)
              AND (:matchday IS NULL OR matchday <= :matchday)
              AND (
                  :team_id IS NULL
                  OR home_team_id = :team_id
                  OR away_team_id = :team_id
              )
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
        ),
        labelled AS (
            SELECT *,
                CASE
                    WHEN season_start_year BETWEEN 2010 AND 2019
                        THEN 'Before (2010/11-2019/20)'
                    WHEN season_start_year = 2020
                        THEN 'During (2020/21)'
                    ELSE 'After (2021/22-2025/26)'
                END AS period,
                CASE
                    WHEN season_start_year = 2020
                     AND (attendance = 0 OR attendance IS NULL)
                        THEN '2020/21 empty (0 or NULL)'
                    WHEN season_start_year = 2020 AND attendance > 0
                        THEN '2020/21 with spectators'
                    ELSE NULL
                END AS covid_split
            FROM scoped
        ),
        periods AS (
            SELECT
                period AS segment,
                CASE period
                    WHEN 'Before (2010/11-2019/20)' THEN 1
                    WHEN 'During (2020/21)' THEN 2
                    ELSE 3
                END AS sort_order,
                COUNT(*) AS matches,
                ROUND(100.0 * COUNT(*) FILTER (
                    WHERE home_goals_ft > away_goals_ft
                ) / COUNT(*), 2) AS home_win_pct,
                ROUND(100.0 * COUNT(*) FILTER (
                    WHERE home_goals_ft = away_goals_ft
                ) / COUNT(*), 2) AS draw_pct,
                ROUND(100.0 * COUNT(*) FILTER (
                    WHERE home_goals_ft < away_goals_ft
                ) / COUNT(*), 2) AS away_win_pct,
                ROUND(AVG(attendance) FILTER (WHERE attendance > 0), 0)
                    AS avg_attendance,
                COUNT(*) FILTER (WHERE attendance = 0) AS zero_attendance
            FROM labelled
            GROUP BY period

            UNION ALL

            SELECT
                covid_split,
                CASE covid_split
                    WHEN '2020/21 empty (0 or NULL)' THEN 4
                    ELSE 5
                END,
                COUNT(*),
                ROUND(100.0 * COUNT(*) FILTER (
                    WHERE home_goals_ft > away_goals_ft
                ) / COUNT(*), 2),
                ROUND(100.0 * COUNT(*) FILTER (
                    WHERE home_goals_ft = away_goals_ft
                ) / COUNT(*), 2),
                ROUND(100.0 * COUNT(*) FILTER (
                    WHERE home_goals_ft < away_goals_ft
                ) / COUNT(*), 2),
                ROUND(AVG(attendance) FILTER (WHERE attendance > 0), 0),
                COUNT(*) FILTER (WHERE attendance = 0)
            FROM labelled
            WHERE covid_split IS NOT NULL
            GROUP BY covid_split
        )
        SELECT *
        FROM periods
        ORDER BY sort_order, segment
    """, {
        "league": league,
        "matchday": matchday,
        "team_id": team_id,
    })


# ============================================================
# 06 MODEL REPORT CARD
# ============================================================

def get_model_metrics(league=None, season=None, matchday=None, team_id=None):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        WITH components AS (
            SELECT
                'Elo model' AS model,
                -LN(GREATEST(
                    CASE actual_outcome
                        WHEN 'home' THEN elo_p_home
                        WHEN 'draw' THEN elo_p_draw
                        ELSE elo_p_away
                    END, 1e-15
                )) AS log_loss_component,
                (elo_p_home - (actual_outcome = 'home')::INT) ^ 2
                    + (elo_p_draw - (actual_outcome = 'draw')::INT) ^ 2
                    + (elo_p_away - (actual_outcome = 'away')::INT) ^ 2
                    AS brier_component,
                CASE
                    WHEN GREATEST(elo_p_home, elo_p_draw, elo_p_away)
                         = CASE actual_outcome
                               WHEN 'home' THEN elo_p_home
                               WHEN 'draw' THEN elo_p_draw
                               ELSE elo_p_away
                           END
                    THEN 1.0 ELSE 0.0
                END AS accuracy_component
            FROM model_prediction_eval e
            JOIN fact_match f ON f.match_id = e.match_id
            WHERE (:league IS NULL OR e.league_shortcut = :league)
              AND (:season IS NULL OR e.season_start_year = :season)
              AND (:matchday IS NULL OR f.matchday <= :matchday)
              AND (
                  :team_id IS NULL
                  OR f.home_team_id = :team_id
                  OR f.away_team_id = :team_id
              )

            UNION ALL

            SELECT
                'Historical baseline' AS model,
                -LN(GREATEST(
                    CASE actual_outcome
                        WHEN 'home' THEN baseline_p_home
                        WHEN 'draw' THEN baseline_p_draw
                        ELSE baseline_p_away
                    END, 1e-15
                )),
                (baseline_p_home - (actual_outcome = 'home')::INT) ^ 2
                    + (baseline_p_draw - (actual_outcome = 'draw')::INT) ^ 2
                    + (baseline_p_away - (actual_outcome = 'away')::INT) ^ 2,
                CASE
                    WHEN GREATEST(
                             baseline_p_home,
                             baseline_p_draw,
                             baseline_p_away
                         )
                         = CASE actual_outcome
                               WHEN 'home' THEN baseline_p_home
                               WHEN 'draw' THEN baseline_p_draw
                               ELSE baseline_p_away
                           END
                    THEN 1.0 ELSE 0.0
                END
            FROM model_prediction_eval e
            JOIN fact_match f ON f.match_id = e.match_id
            WHERE (:league IS NULL OR e.league_shortcut = :league)
              AND (:season IS NULL OR e.season_start_year = :season)
              AND (:matchday IS NULL OR f.matchday <= :matchday)
              AND (
                  :team_id IS NULL
                  OR f.home_team_id = :team_id
                  OR f.away_team_id = :team_id
              )
        )
        SELECT
            model,
            COUNT(*) AS matches,
            ROUND(AVG(brier_component)::numeric, 5) AS brier_score,
            ROUND(AVG(log_loss_component)::numeric, 5) AS log_loss,
            ROUND(100.0 * AVG(accuracy_component), 2) AS accuracy_pct
        FROM components
        GROUP BY model
        ORDER BY brier_score
    """, {
        "league": league,
        "season": season,
        "matchday": matchday,
        "team_id": team_id,
    })


def get_model_calibration(
    model=None, outcome_class=None, league=None, season=None, matchday=None,
    team_id=None,
):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        WITH predictions AS (
            SELECT match_id, 'elo' AS model, 'home' AS outcome_class,
                   elo_p_home AS predicted_probability,
                   (actual_outcome = 'home')::INT AS observed
            FROM model_prediction_eval
            UNION ALL
            SELECT match_id, 'elo', 'draw', elo_p_draw,
                   (actual_outcome = 'draw')::INT
            FROM model_prediction_eval
            UNION ALL
            SELECT match_id, 'elo', 'away', elo_p_away,
                   (actual_outcome = 'away')::INT
            FROM model_prediction_eval
            UNION ALL
            SELECT match_id, 'historical_baseline', 'home', baseline_p_home,
                   (actual_outcome = 'home')::INT
            FROM model_prediction_eval
            UNION ALL
            SELECT match_id, 'historical_baseline', 'draw', baseline_p_draw,
                   (actual_outcome = 'draw')::INT
            FROM model_prediction_eval
            UNION ALL
            SELECT match_id, 'historical_baseline', 'away', baseline_p_away,
                   (actual_outcome = 'away')::INT
            FROM model_prediction_eval
        ),
        scoped AS (
            SELECT e.match_id
            FROM model_prediction_eval e
            JOIN fact_match f ON f.match_id = e.match_id
            WHERE (:league IS NULL OR e.league_shortcut = :league)
              AND (:season IS NULL OR e.season_start_year = :season)
              AND (:matchday IS NULL OR f.matchday <= :matchday)
              AND (
                  :team_id IS NULL
                  OR f.home_team_id = :team_id
                  OR f.away_team_id = :team_id
              )
        ),
        binned AS (
            SELECT
                p.model,
                p.outcome_class,
                p.predicted_probability,
                p.observed,
                LEAST(FLOOR(p.predicted_probability * 10), 9) AS bin_index
            FROM predictions p
            JOIN scoped s ON s.match_id = p.match_id
            WHERE (:model IS NULL OR p.model = :model)
              AND (:outcome_class IS NULL OR p.outcome_class = :outcome_class)
        )
        SELECT
            b.model,
            b.outcome_class,
            b.bin_index / 10.0
                AS bin_lower,
            LEAST(b.bin_index + 1, 10) / 10.0
                AS bin_upper,
            COUNT(*) AS matches,
            AVG(b.predicted_probability) AS predicted_probability,
            AVG(b.observed) AS actual_frequency
        FROM binned b
        GROUP BY b.model, b.outcome_class, b.bin_index
        ORDER BY b.outcome_class, b.model, bin_lower
    """, {
        "model": model,
        "outcome_class": outcome_class,
        "league": league,
        "season": season,
        "matchday": matchday,
        "team_id": team_id,
    })


def get_model_prediction_buckets(
    league=None, season=None, matchday=None, team_id=None
):
    league = _scope(league)
    season = _scope(season)
    matchday = _matchday_scope(matchday)
    return read_query("""
        WITH predictions AS (
            SELECT
                match_id,
                'Elo model' AS model,
                'Home' AS outcome_class,
                elo_p_home AS predicted_probability,
                (actual_outcome = 'home')::INT AS observed
            FROM model_prediction_eval
            UNION ALL
            SELECT match_id, 'Elo model', 'Draw', elo_p_draw,
                   (actual_outcome = 'draw')::INT
            FROM model_prediction_eval
            UNION ALL
            SELECT match_id, 'Elo model', 'Away', elo_p_away,
                   (actual_outcome = 'away')::INT
            FROM model_prediction_eval
            UNION ALL
            SELECT match_id, 'Historical baseline', 'Home', baseline_p_home,
                   (actual_outcome = 'home')::INT
            FROM model_prediction_eval
            UNION ALL
            SELECT match_id, 'Historical baseline', 'Draw', baseline_p_draw,
                   (actual_outcome = 'draw')::INT
            FROM model_prediction_eval
            UNION ALL
            SELECT match_id, 'Historical baseline', 'Away', baseline_p_away,
                   (actual_outcome = 'away')::INT
            FROM model_prediction_eval
        ),
        scoped AS (
            SELECT e.match_id
            FROM model_prediction_eval e
            JOIN fact_match f ON f.match_id = e.match_id
            WHERE (:league IS NULL OR e.league_shortcut = :league)
              AND (:season IS NULL OR e.season_start_year = :season)
              AND (:matchday IS NULL OR f.matchday <= :matchday)
              AND (
                  :team_id IS NULL
                  OR f.home_team_id = :team_id
                  OR f.away_team_id = :team_id
              )
        ),
        binned AS (
            SELECT
                p.model,
                p.outcome_class,
                p.predicted_probability,
                p.observed,
                LEAST(FLOOR(p.predicted_probability * 10), 9) AS bin_index
            FROM predictions p
            JOIN scoped s ON s.match_id = p.match_id
        )
        SELECT
            b.model,
            b.outcome_class,
            b.bin_index / 10.0
                AS bin_lower,
            LEAST(b.bin_index + 1, 10) / 10.0
                AS bin_upper,
            COUNT(*) AS matches,
            ROUND(AVG(b.predicted_probability)::numeric, 4)
                AS predicted_probability,
            ROUND(AVG(b.observed)::numeric, 4) AS actual_frequency
        FROM binned b
        GROUP BY b.model, b.outcome_class, b.bin_index
        ORDER BY b.outcome_class, b.model, bin_lower
    """, {
        "league": league,
        "season": season,
        "matchday": matchday,
        "team_id": team_id,
    })


def get_model_evaluation_scope():
    return read_query("""
        SELECT
            MIN(season_start_year) AS first_test_season,
            MAX(season_start_year) AS last_test_season,
            COUNT(DISTINCT league_shortcut) AS leagues,
            COUNT(*) AS test_matches
        FROM model_prediction_eval
    """).iloc[0]
