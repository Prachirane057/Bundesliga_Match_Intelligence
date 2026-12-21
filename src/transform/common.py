import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

MATCH_DIR = PROJECT_ROOT / "data" / "raw" / "matches"
STANDINGS_DIR = PROJECT_ROOT / "data" / "raw" / "standings"


def load_json_file(file_path):

    with open(file_path, "r", encoding="utf-8-sig") as file:
        data = json.load(file)

    if isinstance(data, dict) and isinstance(data.get("value"), list):
        data = data["value"]

    if not isinstance(data, list):
        raise ValueError(
            f"Expected a list in {file_path}; got {type(data).__name__}"
        )

    return data


def safe_int(value):

    if value is None or value == "":
        return None

    return int(value)


def get_result(match, result_kind, fallback_names=None):

    results = match.get("matchResults") or []

    # First preference: exact resultTypeKind.
    matching = [
        result for result in results
        if result.get("resultTypeKind") == result_kind
    ]

    # Fallback: exact resultName, for older API records
    # where resultTypeKind is Unknown.
    if not matching and fallback_names:

        allowed_names = {
            name.strip().casefold()
            for name in fallback_names
        }

        matching = [
            result for result in results
            if str(result.get("resultName") or "").strip().casefold()
            in allowed_names
        ]

    if not matching:
        return None

    return max(
        matching,
        key=lambda item: item.get("resultOrderID") or 0
    )


def get_halftime_result(match):

    return get_result(
        match,
        "HalfTime",
        fallback_names=["Halbzeit", "Halbzeitergebnis"]
    )


def get_fulltime_result(match):

    return get_result(
        match,
        "After90Minutes",
        fallback_names=["Endergebnis"]
    )


def get_match_files():

    return sorted(MATCH_DIR.glob("*.json"))


def get_standings_files():

    return sorted(STANDINGS_DIR.glob("*.json"))
