
import json
from pathlib import Path

# Find the main project folder automatically
PROJECT_DIR = Path(__file__).resolve().parents[2]

STANDINGS_DIR = PROJECT_DIR / "data" / "raw" / "standings"

STANDINGS_FILE = STANDINGS_DIR / "bl1_2024_standings.json"


def inspect_standings():
    print("\n" + "=" * 60)
    print("BUNDESLIGA STANDINGS INSPECTION")
    print("=" * 60)

    if not STANDINGS_FILE.exists():
        print("\nStandings file not found:", STANDINGS_FILE)

        print("\nAvailable files:")
        if STANDINGS_DIR.exists():
            for file in sorted(STANDINGS_DIR.glob("*.json")):
                print(file.name)
        else:
            print("Standings folder does not exist.")

        return

    with open(STANDINGS_FILE, "r", encoding="utf-8") as file:
        data = json.load(file)

    print("\nFile:", STANDINGS_FILE.name)
    print("Top-level type:", type(data).__name__)

    if isinstance(data, list):
        print("Number of teams:", len(data))

        if data:
            print("\nFirst team record:")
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


if __name__ == "__main__":
    inspect_standings()
