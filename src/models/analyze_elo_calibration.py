import csv
import json
from pathlib import Path
from collections import defaultdict


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "processed"

INPUT_FILE = DATA / "elo_calibration.csv"
SUMMARY_FILE = DATA / "elo_calibration_summary.csv"
REPORT_FILE = DATA / "elo_calibration_report.json"

EXPECTED_MATCHES = 4284
MODELS = ("elo", "historical_baseline")
OUTCOMES = ("home", "draw", "away")


def load_calibration():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(INPUT_FILE)

    with INPUT_FILE.open("r", newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)

        required = {
            "model",
            "outcome_class",
            "bin_lower",
            "bin_upper",
            "count",
            "mean_predicted_probability",
            "observed_frequency"
        }

        if not required.issubset(set(reader.fieldnames or [])):
            raise ValueError(
                f"Calibration CSV missing columns: "
                f"{sorted(required - set(reader.fieldnames or []))}"
            )

        return list(reader)


def analyse(rows):
    grouped = defaultdict(list)

    for row in rows:
        model = row["model"]
        outcome = row["outcome_class"]

        if model not in MODELS or outcome not in OUTCOMES:
            raise ValueError(f"Unexpected calibration category: {model}, {outcome}")

        lower = float(row["bin_lower"])
        upper = float(row["bin_upper"])
        count = int(row["count"])
        predicted = float(row["mean_predicted_probability"])
        observed = float(row["observed_frequency"])

        if not (0 <= lower < upper <= 1):
            raise ValueError("Invalid calibration bin boundaries.")

        if count <= 0:
            raise ValueError("Calibration bin has non-positive count.")

        if not (0 <= predicted <= 1 and 0 <= observed <= 1):
            raise ValueError("Invalid calibration probability.")

        if predicted < lower - 1e-10 or predicted > upper + 1e-10:
            raise ValueError("Mean prediction falls outside its probability bin.")

        grouped[(model, outcome)].append({
            "bin_lower": lower,
            "bin_upper": upper,
            "count": count,
            "mean_predicted_probability": predicted,
            "observed_frequency": observed,
            "absolute_gap": abs(predicted - observed)
        })

    summary = []
    model_reports = {}

    for model in MODELS:
        class_reports = {}

        for outcome in OUTCOMES:
            bins = grouped.get((model, outcome), [])

            if not bins:
                raise ValueError(f"Missing calibration bins for {model}/{outcome}.")

            total = sum(item["count"] for item in bins)

            if total != EXPECTED_MATCHES:
                raise ValueError(
                    f"{model}/{outcome}: expected {EXPECTED_MATCHES} "
                    f"observations, found {total}."
                )

            ece = sum(
                item["count"] / total * item["absolute_gap"]
                for item in bins
            )

            mean_predicted = sum(
                item["count"] * item["mean_predicted_probability"]
                for item in bins
            ) / total

            observed_rate = sum(
                item["count"] * item["observed_frequency"]
                for item in bins
            ) / total

            max_gap = max(item["absolute_gap"] for item in bins)

            class_reports[outcome] = {
                "observations": total,
                "occupied_bins": len(bins),
                "ece": ece,
                "mean_predicted_probability": mean_predicted,
                "observed_frequency": observed_rate,
                "maximum_bin_gap": max_gap
            }

            for item in bins:
                summary.append({
                    "model": model,
                    "outcome_class": outcome,
                    "bin_lower": item["bin_lower"],
                    "bin_upper": item["bin_upper"],
                    "count": item["count"],
                    "mean_predicted_probability":
                        item["mean_predicted_probability"],
                    "observed_frequency": item["observed_frequency"],
                    "absolute_gap": item["absolute_gap"]
                })

        macro_ece = sum(
            class_reports[outcome]["ece"] for outcome in OUTCOMES
        ) / len(OUTCOMES)

        model_reports[model] = {
            "class_results": class_reports,
            "macro_ece": macro_ece,
            "interpretation": (
                "Lower ECE indicates closer agreement between "
                "predicted probabilities and observed frequencies."
            )
        }

    return summary, model_reports


def main():
    print("\n========== ELO CALIBRATION ANALYSIS ==========\n")

    rows = load_calibration()

    summary, reports = analyse(rows)

    DATA.mkdir(parents=True, exist_ok=True)

    with SUMMARY_FILE.open("w", newline="", encoding="utf-8") as file:
        fields = list(summary[0].keys())
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(summary)

    report = {
        "test_seasons": "2019-2025",
        "test_matches_per_class": EXPECTED_MATCHES,
        "number_of_probability_bins": 10,
        "ece_definition": (
            "Sum of bin observation share multiplied by the "
            "absolute difference between mean predicted probability "
            "and observed frequency."
        ),
        "overall_metric": (
            "Macro ECE: arithmetic mean of home, draw and away ECE."
        ),
        "models": reports,
        "caution": (
            "ECE is a descriptive metric and depends on binning. "
            "It does not establish statistical significance."
        )
    }

    REPORT_FILE.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8"
    )

    print("========== CLASS-WISE CALIBRATION ==========")

    for model, result in reports.items():
        print(f"\nMODEL: {model}")

        for outcome, metrics in result["class_results"].items():
            print(
                f"{outcome:<8} "
                f"ECE={metrics['ece']:.6f} | "
                f"Predicted={metrics['mean_predicted_probability']:.4f} | "
                f"Observed={metrics['observed_frequency']:.4f} | "
                f"Max gap={metrics['maximum_bin_gap']:.4f} | "
                f"Bins={metrics['occupied_bins']}"
            )

        print(f"MACRO ECE: {result['macro_ece']:.6f}")

    elo_ece = reports["elo"]["macro_ece"]
    baseline_ece = reports["historical_baseline"]["macro_ece"]

    print("\n========== MODEL CALIBRATION COMPARISON ==========")
    print(f"Elo macro ECE      : {elo_ece:.6f}")
    print(f"Baseline macro ECE : {baseline_ece:.6f}")

    if elo_ece < baseline_ece:
        print("Elo has lower macro calibration error.")
    elif elo_ece > baseline_ece:
        print("Historical baseline has lower macro calibration error.")
    else:
        print("Both models have equal macro calibration error.")

    print("\n========== FILES CREATED ==========")
    print(SUMMARY_FILE)
    print(REPORT_FILE)

    print("\nCALIBRATION ANALYSIS COMPLETED SUCCESSFULLY.\n")


if __name__ == "__main__":
    main()
