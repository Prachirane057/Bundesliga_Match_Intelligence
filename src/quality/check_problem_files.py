
import json
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]
MATCH_DIR = PROJECT_DIR / "data" / "raw" / "matches"

problem_files = [
    "bl2_2024.json",
    "bl2_2025.json"
]

for filename in problem_files:

    file_path = MATCH_DIR / filename

    print("\n" + "=" * 65)
    print("FILE:", filename)
    print("=" * 65)

    if not file_path.exists():
        print("FILE DOES NOT EXIST")
        continue

    print("File size:", file_path.stat().st_size, "bytes")

    try:
        with open(file_path, "r", encoding="utf-8-sig") as file:
            data = json.load(file)

        print("Top-level type:", type(data).__name__)

        if isinstance(data, list):
            print("Number of records:", len(data))

            if data:
                print("\nFirst record:")
                print(json.dumps(data[0], indent=4, ensure_ascii=False))

        elif isinstance(data, dict):
            print("Dictionary keys:", list(data.keys()))

            print("\nJSON content:")
            print(json.dumps(data, indent=4, ensure_ascii=False)[:3000])

        else:
            print("Unexpected data:")
            print(repr(data)[:3000])

    except json.JSONDecodeError as error:
        print("JSON decoding error:", error)

    except Exception as error:
        print("Other error:", error)
