import csv
import json
import math
from pathlib import Path

from sqlalchemy import text
from src.db import engine
from src.models.elo_model import calibrated_outcome_probabilities


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "processed"

PARAMS_FILE = DATA / "elo_model_parameters.json"
PREDICTIONS_FILE = DATA / "elo_test_predictions.csv"
METRICS_FILE = DATA / "elo_evaluation_metrics.json"
CALIBRATION_FILE = DATA / "elo_calibration.csv"

TRAINING_COUNT = 5508
TEST_COUNT = 4284
CLASSES = ("home", "draw", "away")


def expected_home_score(difference):
    return 1.0 / (1.0 + 10.0 ** (-difference / 400.0))


def probabilities(expected, draw_rate):
    home = (1.0 - draw_rate) * expected
    away = (1.0 - draw_rate) * (1.0 - expected)
    return home, draw_rate, away


def actual_outcome(home_goals, away_goals):
    if home_goals > away_goals:
        return 0
    if home_goals == away_goals:
        return 1
    return 2


def calculate_metrics(rows, key):
    log_loss = 0.0
    brier = 0.0
    correct = 0

    for row in rows:
        probs = row[key]
        actual = row["actual_index"]

        if len(probs) != 3:
            raise ValueError("Invalid probability vector.")

        if any(not math.isfinite(p) or p < 0 or p > 1 for p in probs):
            raise ValueError("Invalid probability value.")

        if not math.isclose(sum(probs), 1.0, abs_tol=1e-10):
            raise ValueError("Probabilities do not sum to one.")

        log_loss -= math.log(max(probs[actual], 1e-15))

        brier += sum(
            (probs[i] - (1.0 if i == actual else 0.0)) ** 2
            for i in range(3)
        )

        if max(range(3), key=lambda i: probs[i]) == actual:
            correct += 1

    n = len(rows)

    if not n:
        raise ValueError("No evaluation rows.")

    return {
        "log_loss": log_loss / n,
        "multiclass_brier_score": brier / n,
        "accuracy": correct / n
    }


def build_calibration(rows, key, model_name):
    output = []

    for class_index, class_name in enumerate(CLASSES):
        bins = [[] for _ in range(10)]

        for row in rows:
            p = row[key][class_index]
            bin_index = min(int(p * 10), 9)

            observed = 1.0 if row["actual_index"] == class_index else 0.0
            bins[bin_index].append((p, observed))

        for index, bucket in enumerate(bins):
            if not bucket:
                continue

            output.append({
                "model": model_name,
                "outcome_class": class_name,
                "bin_lower": index / 10,
                "bin_upper": (index + 1) / 10,
                "count": len(bucket),
                "mean_predicted_probability":
                    sum(x[0] for x in bucket) / len(bucket),
                "observed_frequency":
                    sum(x[1] for x in bucket) / len(bucket)
            })

    return output


def write_csv(path, rows, columns):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def main():
    print("\n========== ELO TEST EVALUATION ==========\n")

    if not PARAMS_FILE.exists():
        raise FileNotFoundError(PARAMS_FILE)

    params = json.loads(
        PARAMS_FILE.read_text(encoding="utf-8-sig")
    )

    if params.get("training_seasons") != "2010-2018":
        raise ValueError("Unexpected training season definition.")

    if params.get("test_seasons") != "2019-2025":
        raise ValueError("Unexpected test season definition.")

    k_factor = float(params["k_factor"])
    home_bonus = float(params["home_bonus"])
    draw_rate = float(params["draw_rate"])

    if not 0 <= draw_rate < 1:
        raise ValueError("Invalid training draw rate.")

    with engine.connect() as conn:

        training = conn.execute(text("""
            SELECT home_goals_ft, away_goals_ft
            FROM fact_match
            WHERE is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
              AND season_start_year BETWEEN 2010 AND 2018
        """)).mappings().all()

        test = conn.execute(text("""
            SELECT
                m.match_id,
                m.league_shortcut,
                m.season_start_year,
                m.kickoff_utc,
                m.home_team_id,
                m.away_team_id,
                m.home_goals_ft,
                m.away_goals_ft,
                eh.rating_before AS home_rating_before,
                ea.rating_before AS away_rating_before
            FROM fact_match m
            JOIN elo_rating eh
              ON eh.match_id = m.match_id
             AND eh.team_id = m.home_team_id
            JOIN elo_rating ea
              ON ea.match_id = m.match_id
             AND ea.team_id = m.away_team_id
            WHERE m.is_finished = TRUE
              AND m.home_goals_ft IS NOT NULL
              AND m.away_goals_ft IS NOT NULL
              AND m.season_start_year BETWEEN 2019 AND 2025
            ORDER BY m.kickoff_utc, m.match_id
        """)).mappings().all()

        missing = conn.execute(text("""
            SELECT COUNT(*)
            FROM fact_match m
            LEFT JOIN elo_rating eh
              ON eh.match_id = m.match_id
             AND eh.team_id = m.home_team_id
            LEFT JOIN elo_rating ea
              ON ea.match_id = m.match_id
             AND ea.team_id = m.away_team_id
            WHERE m.is_finished = TRUE
              AND m.home_goals_ft IS NOT NULL
              AND m.away_goals_ft IS NOT NULL
              AND m.season_start_year BETWEEN 2019 AND 2025
              AND (eh.team_id IS NULL OR ea.team_id IS NULL)
        """)).scalar_one()

    if len(training) != TRAINING_COUNT:
        raise ValueError(f"Expected {TRAINING_COUNT} training matches; found {len(training)}.")

    if len(test) != TEST_COUNT:
        raise ValueError(f"Expected {TEST_COUNT} test matches; found {len(test)}.")

    if missing:
        raise ValueError(f"{missing} test matches have missing Elo ratings.")

    if len({r["match_id"] for r in test}) != TEST_COUNT:
        raise ValueError("Duplicate test match IDs detected.")

    # Historical baseline uses training outcomes only.
    training_outcomes = [
        actual_outcome(int(r["home_goals_ft"]), int(r["away_goals_ft"]))
        for r in training
    ]

    baseline = tuple(
        training_outcomes.count(i) / len(training_outcomes)
        for i in range(3)
    )

    if any(p == 0 for p in baseline):
        raise ValueError("Baseline contains a zero probability.")

    evaluation = []

    for match in test:
        home_rating = float(match["home_rating_before"])
        away_rating = float(match["away_rating_before"])

        difference = home_rating + home_bonus - away_rating
        expected = expected_home_score(difference)

        if params.get("outcome_calibration"):
            elo_probs = calibrated_outcome_probabilities(
                params["outcome_calibration"],
                home_rating + home_bonus - away_rating
            )
        else:
            elo_probs = probabilities(expected, draw_rate)

        actual = actual_outcome(
            int(match["home_goals_ft"]),
            int(match["away_goals_ft"])
        )

        evaluation.append({
            "match_id": int(match["match_id"]),
            "league_shortcut": match["league_shortcut"],
            "season_start_year": int(match["season_start_year"]),
            "kickoff_utc": match["kickoff_utc"].isoformat(),
            "home_team_id": int(match["home_team_id"]),
            "away_team_id": int(match["away_team_id"]),
            "home_goals_ft": int(match["home_goals_ft"]),
            "away_goals_ft": int(match["away_goals_ft"]),
            "actual_index": actual,
            "actual_outcome": CLASSES[actual],
            "elo_probs": elo_probs,
            "baseline_probs": baseline
        })

    elo_metrics = calculate_metrics(evaluation, "elo_probs")
    baseline_metrics = calculate_metrics(evaluation, "baseline_probs")

    predictions = []

    for r in evaluation:
        ep = r["elo_probs"]
        bp = r["baseline_probs"]

        predictions.append({
            "match_id": r["match_id"],
            "league_shortcut": r["league_shortcut"],
            "season_start_year": r["season_start_year"],
            "kickoff_utc": r["kickoff_utc"],
            "home_team_id": r["home_team_id"],
            "away_team_id": r["away_team_id"],
            "home_goals_ft": r["home_goals_ft"],
            "away_goals_ft": r["away_goals_ft"],
            "actual_outcome": r["actual_outcome"],
            "elo_p_home": ep[0],
            "elo_p_draw": ep[1],
            "elo_p_away": ep[2],
            "baseline_p_home": bp[0],
            "baseline_p_draw": bp[1],
            "baseline_p_away": bp[2]
        })

    calibration = (
        build_calibration(evaluation, "elo_probs", "elo")
        + build_calibration(evaluation, "baseline_probs", "historical_baseline")
    )

    DATA.mkdir(parents=True, exist_ok=True)

    write_csv(
        PREDICTIONS_FILE,
        predictions,
        list(predictions[0].keys())
    )

    write_csv(
        CALIBRATION_FILE,
        calibration,
        [
            "model", "outcome_class", "bin_lower", "bin_upper",
            "count", "mean_predicted_probability", "observed_frequency"
        ]
    )

    report = {
        "training_seasons": "2010-2018",
        "test_seasons": "2019-2025",
        "training_matches": len(training),
        "test_matches": len(evaluation),
        "test_data_used_for_fitting": False,
        "elo_parameters": {
            "k_factor": k_factor,
            "home_bonus": home_bonus,
            "draw_rate": draw_rate
        },
        "baseline_probabilities": {
            "home": baseline[0],
            "draw": baseline[1],
            "away": baseline[2]
        },
        "metrics": {
            "elo": elo_metrics,
            "historical_baseline": baseline_metrics
        },
        "brier_score_definition":
            "Mean sum of squared errors across the three outcome probabilities.",
        "calibration_bins": 10
    }

    METRICS_FILE.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8"
    )

    print(f"Training matches       : {len(training):,}")
    print(f"Test matches           : {len(evaluation):,}")
    print(f"Missing Elo rating pairs: {missing}")

    print("\n========== BASELINE PROBABILITIES ==========")
    print(f"Home: {baseline[0]:.4f}")
    print(f"Draw: {baseline[1]:.4f}")
    print(f"Away: {baseline[2]:.4f}")

    print("\n========== TEST METRICS ==========")
    print(f"{'Metric':<27}{'Elo':>14}{'Baseline':>14}")

    for metric in ("log_loss", "multiclass_brier_score", "accuracy"):
        print(
            f"{metric:<27}"
            f"{elo_metrics[metric]:>14.6f}"
            f"{baseline_metrics[metric]:>14.6f}"
        )

    print("\n========== FILES CREATED ==========")
    print(PREDICTIONS_FILE)
    print(CALIBRATION_FILE)
    print(METRICS_FILE)

    print("\nELO TEST EVALUATION COMPLETED SUCCESSFULLY.\n")


if __name__ == "__main__":
    main()
