
import json
from pathlib import Path

# Find the main project folder automatically
PROJECT_DIR = Path(__file__).resolve().parents[2]

MATCH_FILE = (
    PROJECT_DIR / "data" / "raw" / "matches" / "bl1_2024.json"
)

STANDINGS_FILE = (
    PROJECT_DIR / "data" / "raw" / "standings" / "bl1_2024_standings.json"
)


def inspect_file(file_path, title):
    print("\n" + "=" * 60)
    print(title)
    print("=" * 60)

    if not file_path.exists():
        print("FILE NOT FOUND:", file_path)
        return

    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    print("File:", file_path.name)
    print("Top-level type:", type(data).__name__)

    if isinstance(data, list):
        print("Number of records:", len(data))

        if data:
            print("\nFirst record:")
            print(json.dumps(data[0], indent=4, ensure_ascii=False))

            print("\nAvailable fields:")
            if isinstance(data[0], dict):
                print(list(data[0].keys()))

    elif isinstance(data, dict):
        print("\nAvailable fields:")
        print(list(data.keys()))

        print("\nComplete JSON data:")
        print(json.dumps(data, indent=4, ensure_ascii=False))

    else:
        print("\nData:")
        print(data)


# Inspect both datasets
inspect_file(MATCH_FILE, "MATCH DATA")
inspect_file(STANDINGS_FILE, "STANDINGS DATA")
