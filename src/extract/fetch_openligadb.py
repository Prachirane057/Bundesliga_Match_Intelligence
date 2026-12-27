import argparse
import json
import time
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


PROJECT_ROOT = Path(__file__).resolve().parents[2]

API_BASE = "https://api.openligadb.de"

LEAGUES = ("bl1", "bl2")
FIRST_SEASON = 2010
LAST_SEASON = 2025

EXPECTED_MATCHES = 306
EXPECTED_STANDINGS = 18

TIMEOUT = (10, 60)


def create_session():
    retry_strategy = Retry(
        total=4,
        connect=4,
        read=4,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
        respect_retry_after_header=True,
    )

    adapter = HTTPAdapter(max_retries=retry_strategy)

    session = requests.Session()
    session.mount("https://", adapter)
    session.headers.update({
        "User-Agent": "Bundesliga-Match-Intelligence/1.0"
    })

    return session


def normalize_response(data, description):
    if isinstance(data, dict) and isinstance(data.get("value"), list):
        data = data["value"]

    if not isinstance(data, list):
        raise ValueError(
            f"{description}: expected a JSON list, "
            f"received {type(data).__name__}"
        )

    return data


def fetch_json(session, endpoint):
    url = f"{API_BASE}/{endpoint}"

    response = session.get(url, timeout=TIMEOUT)
    response.raise_for_status()

    try:
        return response.json()
    except requests.exceptions.JSONDecodeError as exc:
        raise ValueError(
            f"API returned invalid JSON for {url}"
        ) from exc


def validate_matches(matches, league, season):
    if len(matches) != EXPECTED_MATCHES:
        raise ValueError(
            f"Expected {EXPECTED_MATCHES} matches, received {len(matches)}"
        )

    match_ids = []

    for index, match in enumerate(matches):
        if not isinstance(match, dict):
            raise ValueError(f"Match record {index} is not an object")

        match_id = match.get("matchID")

        if match_id is None:
            raise ValueError(f"Match record {index} has no matchID")

        match_ids.append(match_id)

        if not match.get("matchDateTime"):
            raise ValueError(f"Match {match_id} has no matchDateTime")

        if not isinstance(match.get("team1"), dict):
            raise ValueError(f"Match {match_id} has invalid home team")

        if not isinstance(match.get("team2"), dict):
            raise ValueError(f"Match {match_id} has invalid away team")

        if not match["team1"].get("teamId"):
            raise ValueError(f"Match {match_id} has no home team ID")

        if not match["team2"].get("teamId"):
            raise ValueError(f"Match {match_id} has no away team ID")

        if str(match.get("leagueShortcut", "")).casefold() != league:
            raise ValueError(
                f"Match {match_id} belongs to an unexpected league"
            )

        if str(match.get("leagueSeason", "")) != str(season):
            raise ValueError(
                f"Match {match_id} belongs to an unexpected season"
            )

    if len(match_ids) != len(set(match_ids)):
        raise ValueError("Duplicate match IDs detected")


def validate_standings(standings):
    if len(standings) != EXPECTED_STANDINGS:
        raise ValueError(
            f"Expected {EXPECTED_STANDINGS} standings records, "
            f"received {len(standings)}"
        )

    team_ids = []

    for index, record in enumerate(standings):
        if not isinstance(record, dict):
            raise ValueError(
                f"Standings record {index} is not an object"
            )

        team_id = record.get("teamId") or record.get("teamInfoId")

        if team_id is None:
            raise ValueError(
                f"Standings record {index} has no team identifier"
            )

        team_ids.append(team_id)

    if len(team_ids) != len(set(team_ids)):
        raise ValueError("Duplicate team IDs in standings response")


def fetch_dataset(league, season, output_root, overwrite=False,
                  skip_existing=False):
    output_root = Path(output_root)

    match_path = output_root / "matches" / f"{league}_{season}.json"
    standings_path = (
        output_root / "standings" /
        f"{league}_{season}_standings.json"
    )

    match_exists = match_path.exists()
    standings_exists = standings_path.exists()

    if match_exists and standings_exists and skip_existing:
        print(f"SKIP: {league}_{season} already exists")
        return "SKIPPED"

    if match_exists != standings_exists:
        raise FileExistsError(
            f"Incomplete existing dataset for {league}_{season}. "
            "Inspect the files before continuing."
        )

    if match_exists and not overwrite:
        raise FileExistsError(
            f"{league}_{season} already exists. "
            "Use a new output folder or explicitly enable overwrite."
        )

    print(f"\nFetching {league.upper()} {season}/{str(season + 1)[-2:]}")

    session = create_session()

    try:
        match_data = fetch_json(
            session,
            f"getmatchdata/{league}/{season}"
        )

        time.sleep(1)

        standings_data = fetch_json(
            session,
            f"getbltable/{league}/{season}"
        )

    finally:
        session.close()

    matches = normalize_response(match_data, "Match response")
    standings = normalize_response(standings_data, "Standings response")

    validate_matches(matches, league, season)
    validate_standings(standings)

    match_path.parent.mkdir(parents=True, exist_ok=True)
    standings_path.parent.mkdir(parents=True, exist_ok=True)

    match_temp = match_path.with_suffix(match_path.suffix + ".tmp")
    standings_temp = standings_path.with_suffix(
        standings_path.suffix + ".tmp"
    )

    try:
        match_temp.write_text(
            json.dumps(matches, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

        standings_temp.write_text(
            json.dumps(standings, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

        for temporary in (match_temp, standings_temp):
            saved = json.loads(
                temporary.read_text(encoding="utf-8")
            )

            if not isinstance(saved, list):
                raise ValueError(f"Invalid saved JSON: {temporary}")

        match_temp.replace(match_path)
        standings_temp.replace(standings_path)

    finally:
        for temporary in (match_temp, standings_temp):
            if temporary.exists():
                temporary.unlink()

    print("PASS: Both API responses validated")
    print(f"Matches saved: {len(matches)}")
    print(f"Standings saved: {len(standings)}")

    return "SUCCESS"


def main():
    parser = argparse.ArgumentParser(
        description="OpenLigaDB Bundesliga data extraction"
    )

    parser.add_argument("--all", action="store_true")

    parser.add_argument("--league", choices=LEAGUES)
    parser.add_argument("--season", type=int)

    parser.add_argument(
        "--output-root",
        default=str(PROJECT_ROOT / "data" / "extraction_test")
    )

    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--skip-existing", action="store_true")
    parser.add_argument(
        "--incremental",
        action="store_true",
        help="Fetch only unfinished seasons or seasons with changed API match updates.",
    )

    args = parser.parse_args()

    if args.all:
        if args.league is not None or args.season is not None:
            parser.error("--all cannot be combined with --league or --season")

        datasets = [
            (league, season)
            for season in range(FIRST_SEASON, LAST_SEASON + 1)
            for league in LEAGUES
        ]

    else:
        if args.league is None or args.season is None:
            parser.error("Provide --all OR both --league and --season")

        if not FIRST_SEASON <= args.season <= LAST_SEASON:
            parser.error(
                f"Season must be between {FIRST_SEASON} and {LAST_SEASON}"
            )

        datasets = [(args.league, args.season)]

    if args.incremental:
        incremental_datasets = []
        output_root = Path(args.output_root)
        session = create_session()
        try:
            for league, season in datasets:
                match_path = output_root / "matches" / f"{league}_{season}.json"
                if not match_path.exists():
                    incremental_datasets.append((league, season))
                    continue

                try:
                    cached = json.loads(match_path.read_text(encoding="utf-8"))
                except Exception:
                    incremental_datasets.append((league, season))
                    continue

                if not cached:
                    incremental_datasets.append((league, season))
                    continue

                season_finished = (
                    len(cached) == 306
                    and all(bool(match.get("matchIsFinished")) for match in cached)
                )
                if season_finished:
                    continue

                live = fetch_json(session, f"getmatchdata/{league}/{season}")
                live = normalize_response(live, "Incremental match response")
                time.sleep(1)

                def updates(records):
                    return sorted({
                        str(record.get("lastUpdateDateTime") or "")
                        for record in records
                    })

                if updates(cached) != updates(live):
                    incremental_datasets.append((league, season))
        finally:
            session.close()

        datasets = incremental_datasets
        print(
            f"INCREMENTAL EXTRACTION: {len(datasets)} dataset(s) require refresh."
        )

    results = {"SUCCESS": 0, "SKIPPED": 0, "FAILED": 0}

    for index, (league, season) in enumerate(datasets):
        try:
            status = fetch_dataset(
                league=league,
                season=season,
                output_root=args.output_root,
                overwrite=args.overwrite or args.incremental,
                skip_existing=args.skip_existing
            )

            results[status] += 1

        except Exception as exc:
            results["FAILED"] += 1
            print(f"FAILED: {league}_{season}: {exc}")
            raise

        if index < len(datasets) - 1:
            time.sleep(1)

    print("\n========== EXTRACTION SUMMARY ==========")
    print("Successful:", results["SUCCESS"])
    print("Skipped:", results["SKIPPED"])
    print("Failed:", results["FAILED"])
    print("Total:", len(datasets))


if __name__ == "__main__":
    main()
