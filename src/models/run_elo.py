import json
from pathlib import Path

from sqlalchemy import MetaData, Table, text
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.db import engine
from src.models.elo_model import (
    build_elo_history,
    get_project_elo_parameters,
    fit_outcome_calibration
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

PARAMETERS_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "elo_model_parameters.json"
)

EXPECTED_MATCHES = 9792
EXPECTED_RATING_ROWS = EXPECTED_MATCHES * 2


def main():
    print("\n========== ELO MODEL BUILD STARTED ==========\n")

    with engine.connect() as connection:
        match_rows = connection.execute(text("""
            SELECT
                match_id,
                league_shortcut,
                season_start_year,
                kickoff_utc,
                home_team_id,
                away_team_id,
                home_goals_ft,
                away_goals_ft
            FROM fact_match
            WHERE is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
            ORDER BY kickoff_utc, match_id
        """)).mappings().all()

    matches = [dict(row) for row in match_rows]

    if len(matches) != EXPECTED_MATCHES:
        raise ValueError(
            f"Expected {EXPECTED_MATCHES:,} finished matches, "
            f"found {len(matches):,}."
        )

    if any(match["kickoff_utc"] is None for match in matches):
        raise ValueError("A finished match has no kickoff timestamp.")

    training_matches = [
        match for match in matches
        if 2010 <= int(match["season_start_year"]) <= 2018
    ]

    test_matches = [
        match for match in matches
        if 2019 <= int(match["season_start_year"]) <= 2025
    ]

    if len(training_matches) != 5508:
        raise ValueError(
            f"Expected 5,508 training matches, "
            f"found {len(training_matches):,}."
        )

    if len(test_matches) != 4284:
        raise ValueError(
            f"Expected 4,284 test matches, "
            f"found {len(test_matches):,}."
        )

    print(f"Total finished matches : {len(matches):,}")
    print(f"Training matches       : {len(training_matches):,}")
    print(f"Test matches           : {len(test_matches):,}")

    # Select project Elo parameters and fit their training loss/calibration
    # exclusively on 2010-2018.
    parameters = get_project_elo_parameters(training_matches)
    parameters["outcome_calibration"] = fit_outcome_calibration(
        training_matches,
        parameters["k_factor"],
        parameters["home_bonus"],
        parameters["draw_rate"]
    )

    print("\n========== SELECTED ELO PARAMETERS ==========\n")
    print(f"Base K-factor        : {parameters['k_factor']}")
    print(f"Home advantage       : {parameters['home_bonus']} Elo points")
    print(f"Training draw rate   : {parameters['draw_rate']:.4f}")
    print(f"Training log loss    : {parameters['training_log_loss']:.5f}")

    # Generate historical ratings with the selected parameters.
    history, _ = build_elo_history(
        matches,
        parameters["k_factor"],
        parameters["home_bonus"],
        parameters["draw_rate"]
    )

    if len(history) != EXPECTED_RATING_ROWS:
        raise ValueError(
            f"Expected {EXPECTED_RATING_ROWS:,} Elo rows, "
            f"found {len(history):,}."
        )

    keys = [
        (row["team_id"], row["match_id"])
        for row in history
    ]

    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate Elo primary keys detected.")

    if any(row["k_factor"] <= 0 for row in history):
        raise ValueError("Non-positive effective K-factor detected.")

    # Atomic refresh of elo_rating.
    with engine.begin() as connection:
        metadata = MetaData()

        elo_table = Table(
            "elo_rating",
            metadata,
            autoload_with=connection
        )

        required_columns = {
            "team_id",
            "match_id",
            "rating_before",
            "rating_after",
            "k_factor"
        }

        missing_columns = required_columns - set(elo_table.c.keys())

        if missing_columns:
            raise ValueError(
                f"elo_rating is missing columns: {sorted(missing_columns)}"
            )

        connection.execute(text("DELETE FROM elo_rating"))

        for start in range(0, len(history), 1000):
            batch = history[start:start + 1000]

            statement = pg_insert(elo_table).values(batch)
            connection.execute(statement)

    parameters.update({
        "model": "Elo with home advantage and goal-difference multiplier",
        "rating_initialization": 1500,
        "rating_scope": (
            "Shared across BL1 and BL2; existing team ratings "
            "carry across leagues."
        ),
        "goal_difference_multiplier": (
            "ln(goal_difference + 1) * 2.2 / "
            "(2.2 + 0.001 * abs(rating_difference)); "
            "draw multiplier = 1."
        ),
        "test_seasons": "2019-2025",
        "total_matches_processed": len(matches),
        "elo_rows_written": len(history)
    })

    PARAMETERS_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    PARAMETERS_FILE.write_text(
        json.dumps(parameters, indent=4),
        encoding="utf-8"
    )

    print("\n========== DATABASE LOAD ==========\n")
    print(f"Elo rows written : {len(history):,}")
    print(f"Parameters saved : {PARAMETERS_FILE}")

    print("\nELO MODEL BUILD COMPLETED SUCCESSFULLY.\n")


if __name__ == "__main__":
    main()
