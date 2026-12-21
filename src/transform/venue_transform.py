import pandas as pd

from src.transform.common import (
    get_match_files,
    load_json_file
)


def transform_venues():

    records = {}

    for file_path in get_match_files():

        matches = load_json_file(file_path)

        for match in matches:

            location = match.get("location") or {}

            venue_id = location.get("locationID")

            if venue_id is None:
                continue

            venue_id = int(venue_id)

            records[venue_id] = {

                "venue_id": venue_id,

                "city": location.get("locationCity"),

                "stadium": location.get("locationStadium")
            }

    df = pd.DataFrame(
        list(records.values()),
        columns=["venue_id", "city", "stadium"]
    )

    if df["venue_id"].duplicated().any():
        raise ValueError("Duplicate venue IDs found.")

    return df
