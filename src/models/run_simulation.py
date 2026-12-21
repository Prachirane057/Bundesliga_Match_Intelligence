from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sqlalchemy import text

from src.db import engine


# ============================================================
# CONFIGURATION
# ============================================================

N_SIMS = 10_000
SNAPSHOTS = (10, 20, 30)
PRIOR_MATCHES = 5.0
RANDOM_SEED = 20261221

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_FILE = PROJECT_ROOT / "data" / "processed" / "simulation_results.csv"


# ============================================================
# DATABASE INPUT
# ============================================================

def load_data():
    match_query = text("""
        SELECT
            match_id,
            league_shortcut,
            season_start_year,
            matchday,
            home_team_id,
            away_team_id,
            home_goals_ft,
            away_goals_ft,
            is_finished
        FROM fact_match
        ORDER BY league_shortcut, season_start_year, matchday, match_id
    """)

    team_query = text("""
        SELECT team_id, team_name
        FROM dim_team
    """)

    with engine.connect() as conn:
        matches = pd.read_sql_query(match_query, conn)
        teams = pd.read_sql_query(team_query, conn)

    required = [
        "match_id", "league_shortcut", "season_start_year",
        "matchday", "home_team_id", "away_team_id",
        "home_goals_ft", "away_goals_ft", "is_finished"
    ]

    if matches[required].isnull().any().any():
        raise ValueError("Match data contains NULL values.")

    if not matches["is_finished"].all():
        raise ValueError("Unfinished matches found. Simulation requires completed seasons.")

    if matches["match_id"].duplicated().any():
        raise ValueError("Duplicate match IDs found.")

    if teams["team_id"].duplicated().any():
        raise ValueError("Duplicate team IDs found.")

    return matches, teams.set_index("team_id")["team_name"].to_dict()


# ============================================================
# TEAM STRENGTH ESTIMATION
# Only matches up to the selected matchday are used.
# ============================================================

def estimate_strengths(past, team_ids):

    league_home_avg = float(past["home_goals_ft"].mean())
    league_away_avg = float(past["away_goals_ft"].mean())

    if league_home_avg <= 0 or league_away_avg <= 0:
        raise ValueError("Invalid league goal averages.")

    home_stats = (
        past.groupby("home_team_id")
        .agg(
            played=("match_id", "count"),
            scored=("home_goals_ft", "sum"),
            conceded=("away_goals_ft", "sum")
        )
        .reindex(team_ids)
        .fillna(0)
    )

    away_stats = (
        past.groupby("away_team_id")
        .agg(
            played=("match_id", "count"),
            scored=("away_goals_ft", "sum"),
            conceded=("home_goals_ft", "sum")
        )
        .reindex(team_ids)
        .fillna(0)
    )

    # Smoothed rates: five prior matches at league-average strength.
    home_attack_rate = (
        home_stats["scored"] + PRIOR_MATCHES * league_home_avg
    ) / (home_stats["played"] + PRIOR_MATCHES)

    home_defence_rate = (
        home_stats["conceded"] + PRIOR_MATCHES * league_away_avg
    ) / (home_stats["played"] + PRIOR_MATCHES)

    away_attack_rate = (
        away_stats["scored"] + PRIOR_MATCHES * league_away_avg
    ) / (away_stats["played"] + PRIOR_MATCHES)

    away_defence_rate = (
        away_stats["conceded"] + PRIOR_MATCHES * league_home_avg
    ) / (away_stats["played"] + PRIOR_MATCHES)

    strengths = {
        "home_attack": (home_attack_rate / league_home_avg).to_numpy(),
        "home_defence": (home_defence_rate / league_away_avg).to_numpy(),
        "away_attack": (away_attack_rate / league_away_avg).to_numpy(),
        "away_defence": (away_defence_rate / league_home_avg).to_numpy(),
        "league_home_avg": league_home_avg,
        "league_away_avg": league_away_avg,
    }

    return strengths


# ============================================================
# CURRENT TABLE AT SNAPSHOT
# ============================================================

def calculate_current_table(past, team_ids):

    n_teams = len(team_ids)
    team_index = {team_id: i for i, team_id in enumerate(team_ids)}

    points = np.zeros(n_teams, dtype=np.int64)

    home_stats = (
        past.groupby("home_team_id")
        .agg(
            scored=("home_goals_ft", "sum"),
            conceded=("away_goals_ft", "sum")
        )
        .reindex(team_ids)
        .fillna(0)
    )

    away_stats = (
        past.groupby("away_team_id")
        .agg(
            scored=("away_goals_ft", "sum"),
            conceded=("home_goals_ft", "sum")
        )
        .reindex(team_ids)
        .fillna(0)
    )

    goals_for = (
        home_stats["scored"].to_numpy(dtype=np.int64)
        + away_stats["scored"].to_numpy(dtype=np.int64)
    )

    goals_against = (
        home_stats["conceded"].to_numpy(dtype=np.int64)
        + away_stats["conceded"].to_numpy(dtype=np.int64)
    )

    for row in past.itertuples(index=False):
        h = team_index[int(row.home_team_id)]
        a = team_index[int(row.away_team_id)]

        if row.home_goals_ft > row.away_goals_ft:
            points[h] += 3
        elif row.home_goals_ft < row.away_goals_ft:
            points[a] += 3
        else:
            points[h] += 1
            points[a] += 1

    return points, goals_for, goals_against


# ============================================================
# MONTE CARLO ENGINE
# ============================================================

def simulate_snapshot(
    season_matches,
    league,
    season,
    as_of_matchday,
    team_names
):

    past = season_matches[
        season_matches["matchday"] <= as_of_matchday
    ].copy()

    future = season_matches[
        season_matches["matchday"] > as_of_matchday
    ].copy()

    team_ids = sorted(
        set(season_matches["home_team_id"].astype(int))
        | set(season_matches["away_team_id"].astype(int))
    )

    n_teams = len(team_ids)

    if n_teams != 18:
        raise ValueError(
            f"{league} {season}: expected 18 teams, found {n_teams}."
        )

    if past.empty or future.empty:
        raise ValueError(
            f"{league} {season}, matchday {as_of_matchday}: "
            "past or future fixtures are missing."
        )

    team_index = {team_id: i for i, team_id in enumerate(team_ids)}

    strengths = estimate_strengths(past, team_ids)

    current_points, current_gf, current_ga = (
        calculate_current_table(past, team_ids)
    )

    # Each simulation starts with the actual table at this snapshot.
    points = np.broadcast_to(
        current_points, (N_SIMS, n_teams)
    ).copy()

    goals_for = np.broadcast_to(
        current_gf, (N_SIMS, n_teams)
    ).copy()

    goals_against = np.broadcast_to(
        current_ga, (N_SIMS, n_teams)
    ).copy()

    rng_seed = (
        RANDOM_SEED
        + int(season) * 100
        + int(as_of_matchday)
        + (1 if league == "bl1" else 2)
    )

    rng = np.random.default_rng(rng_seed)

    # Future match results are generated independently.
    # Actual future scores are never read by this simulation.
    for match in future.itertuples(index=False):

        h = team_index[int(match.home_team_id)]
        a = team_index[int(match.away_team_id)]

        lambda_home = (
            strengths["league_home_avg"]
            * strengths["home_attack"][h]
            * strengths["away_defence"][a]
        )

        lambda_away = (
            strengths["league_away_avg"]
            * strengths["away_attack"][a]
            * strengths["home_defence"][h]
        )

        # Numerical safety bounds for goal expectations.
        lambda_home = float(np.clip(lambda_home, 0.05, 5.0))
        lambda_away = float(np.clip(lambda_away, 0.05, 5.0))

        simulated_home_goals = rng.poisson(
            lambda_home, size=N_SIMS
        )

        simulated_away_goals = rng.poisson(
            lambda_away, size=N_SIMS
        )

        home_win = simulated_home_goals > simulated_away_goals
        away_win = simulated_home_goals < simulated_away_goals
        draw = simulated_home_goals == simulated_away_goals

        points[:, h] += 3 * home_win + draw
        points[:, a] += 3 * away_win + draw

        goals_for[:, h] += simulated_home_goals
        goals_for[:, a] += simulated_away_goals

        goals_against[:, h] += simulated_away_goals
        goals_against[:, a] += simulated_home_goals

    goal_difference = goals_for - goals_against

    # Bundesliga ranking: points, goal difference, goals scored.
    # np.lexsort uses its last key as the primary sort key.
    ranking = np.lexsort(
        (goals_for, goal_difference, points),
        axis=1
    )[:, ::-1]

    title_counts = np.bincount(
        ranking[:, 0], minlength=n_teams
    )

    top4_counts = np.bincount(
        ranking[:, :4].ravel(), minlength=n_teams
    )

    relegation_counts = np.bincount(
        ranking[:, -3:].ravel(), minlength=n_teams
    )

    expected_points = points.mean(axis=0)

    records = []

    for i, team_id in enumerate(team_ids):

        records.append({
            "league_shortcut": league,
            "season_start_year": int(season),
            "as_of_matchday": int(as_of_matchday),
            "team_id": int(team_id),
            "team_name": team_names.get(team_id, str(team_id)),
            "expected_points": round(float(expected_points[i]), 1),
            "p_title": round(float(title_counts[i] / N_SIMS), 4),
            "p_top4": round(float(top4_counts[i] / N_SIMS), 4),
            "p_relegation": round(
                float(relegation_counts[i] / N_SIMS), 4
            ),
            "n_sims": N_SIMS,
        })

    # Validate probabilities before returning results.
    result = pd.DataFrame(records)

    for column in ["p_title", "p_top4", "p_relegation"]:
        if not result[column].between(0, 1).all():
            raise ValueError(f"Invalid probability in {column}.")

    if not np.isclose(result["p_title"].sum(), 1.0, atol=0.001):
        raise ValueError("Title probabilities do not sum to 1.")

    if not np.isclose(result["p_top4"].sum(), 4.0, atol=0.001):
        raise ValueError("Top-4 probabilities do not sum to 4.")

    if not np.isclose(
        result["p_relegation"].sum(), 3.0, atol=0.001
    ):
        raise ValueError("Relegation probabilities do not sum to 3.")

    if (result["expected_points"] < current_points).any():
        raise ValueError("Expected points are below current points.")

    print(
        f"PASS: {league} {season} | MD {as_of_matchday} | "
        f"Past: {len(past)} | Future: {len(future)}"
    )

    return records


# ============================================================
# DATABASE SAVE
# ============================================================

def save_results(records):

    insert_sql = text("""
        INSERT INTO sim_results (
            league_shortcut,
            season_start_year,
            as_of_matchday,
            team_id,
            expected_points,
            p_title,
            p_top4,
            p_relegation,
            n_sims,
            run_at
        )
        VALUES (
            :league_shortcut,
            :season_start_year,
            :as_of_matchday,
            :team_id,
            :expected_points,
            :p_title,
            :p_top4,
            :p_relegation,
            :n_sims,
            :run_at
        )
        ON CONFLICT (
            league_shortcut,
            season_start_year,
            as_of_matchday,
            team_id
        )
        DO UPDATE SET
            expected_points = EXCLUDED.expected_points,
            p_title = EXCLUDED.p_title,
            p_top4 = EXCLUDED.p_top4,
            p_relegation = EXCLUDED.p_relegation,
            n_sims = EXCLUDED.n_sims,
            run_at = EXCLUDED.run_at
    """)

    run_at = datetime.now(timezone.utc)

    database_records = []

    for row in records:
        database_records.append({
            key: value
            for key, value in row.items()
            if key != "team_name"
        } | {"run_at": run_at})

    # All records are inserted in one transaction.
    with engine.begin() as conn:
        conn.execute(insert_sql, database_records)

    print(f"\nDatabase records saved: {len(database_records)}")


# ============================================================
# MAIN
# ============================================================

def main():

    print("\n========== MONTE CARLO SIMULATION ==========")
    print(f"Iterations per snapshot: {N_SIMS:,}")
    print(f"Snapshots: {SNAPSHOTS}")

    matches, team_names = load_data()

    all_records = []

    season_groups = matches.groupby(
        ["league_shortcut", "season_start_year"],
        sort=True
    )

    for (league, season), season_matches in season_groups:

        season_matches = season_matches.copy()

        if len(season_matches) != 306:
            raise ValueError(
                f"{league} {season}: expected 306 matches, "
                f"found {len(season_matches)}."
            )

        if season_matches["matchday"].nunique() != 34:
            raise ValueError(
                f"{league} {season}: expected 34 distinct matchdays."
            )

        if season_matches["matchday"].min() != 1:
            raise ValueError(f"{league} {season}: matchday does not start at 1.")

        if season_matches["matchday"].max() != 34:
            raise ValueError(f"{league} {season}: matchday does not end at 34.")

        for snapshot in SNAPSHOTS:
            records = simulate_snapshot(
                season_matches,
                league,
                season,
                snapshot,
                team_names
            )
            all_records.extend(records)

    results = pd.DataFrame(all_records)

    expected_rows = 16 * 2 * len(SNAPSHOTS) * 18

    if len(results) != expected_rows:
        raise ValueError(
            f"Expected {expected_rows} rows, got {len(results)}."
        )

    if results.duplicated(
        ["league_shortcut", "season_start_year",
         "as_of_matchday", "team_id"]
    ).any():
        raise ValueError("Duplicate simulation records detected.")

    if not (results["n_sims"] == N_SIMS).all():
        raise ValueError("Incorrect simulation iteration count.")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(OUTPUT_FILE, index=False)

    save_results(all_records)

    print("\n========== SIMULATION COMPLETE ==========")
    print(f"Total records: {len(results):,}")
    print(f"Seasons: {results['season_start_year'].nunique()}")
    print(f"Leagues: {results['league_shortcut'].nunique()}")
    print(f"Snapshots: {sorted(results['as_of_matchday'].unique())}")
    print(f"Simulations per snapshot: {N_SIMS:,}")
    print(f"CSV output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
