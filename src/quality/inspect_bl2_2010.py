import json
from pathlib import Path
import pandas as pd

root = Path(__file__).resolve().parents[2]
folder = root / "data" / "raw" / "standings"

files = list(folder.glob("*bl2*2010*"))

print("\n========== LOCATING ORIGINAL STANDINGS ==========\n")

if not files:
    raise FileNotFoundError(f"No matching file found in {folder}")

for file in files:
    print("Found:", file.name)

file = files[0]
data = json.loads(file.read_text(encoding="utf-8-sig"))

if isinstance(data, dict):
    data = data.get("value", data)

print("\nSelected file:", file.name)
print("Raw record count:", len(data))

print("\n========== FIRST 3 RAW RECORDS ==========\n")
for record in data[:3]:
    print(json.dumps(record, indent=2, ensure_ascii=False))

print("\n========== RAW STANDINGS SUMMARY ==========\n")

for field in ["points", "goals", "opponentGoals", "matches",
              "won", "draw", "lost", "goalDiff"]:
    values = [r.get(field) for r in data]
    nonzero = sum(
        1 for v in values
        if v is not None and v != 0
    )
    print(f"{field:<20}: {nonzero} non-zero records")

print("\n========== TRANSFORMED CSV CHECK ==========\n")

csv = pd.read_csv(root / "data" / "processed" / "standings.csv")
subset = csv[
    (csv["league_shortcut"] == "bl2") &
    (csv["season_start_year"] == 2010)
]

print(subset.head(3).to_string(index=False))
