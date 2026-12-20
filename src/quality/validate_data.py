
import json
import csv
from pathlib import Path
from collections import Counter

PROJECT_DIR = Path(__file__).resolve().parents[2]

MATCH_DIR = PROJECT_DIR / "data" / "raw" / "matches"
REPORT_DIR = PROJECT_DIR / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

LEAGUES = ["bl1", "bl2"]
SEASONS = range(2010, 2026)

audit_rows = []
global_match_ids = {}
result_types = Counter()


def get_value(record, key):
    value = record.get(key)
    return value if value not in (None, "") else None


for league in LEAGUES:
    for season in SEASONS:

        filename = f"{league}_{season}.json"
        file_path = MATCH_DIR / filename

        row = {
            "file": filename,
            "league": league,
            "season": season,
            "status": "OK",
            "match_count": 0,
            "unique_match_ids": 0,
            "duplicate_match_ids": 0,
            "missing_match_id": 0,
            "missing_date": 0,
            "missing_home_team": 0,
            "missing_away_team": 0,
            "missing_results": 0,
            "result_types": ""
        }

        if not file_path.exists():
            row["status"] = "FILE MISSING"
            audit_rows.append(row)
            continue

        try:
            with open(file_path, "r", encoding="utf-8-sig") as file:
                matches = json.load(file)

            if not isinstance(matches, list):
                row["status"] = "NOT A JSON LIST"
                audit_rows.append(row)
                continue

            row["match_count"] = len(matches)

            ids_in_file = []

            for match in matches:
                match_id = get_value(match, "matchID")
                match_date = get_value(match, "matchDateTime")
                home_team = get_value(match, "team1")
                away_team = get_value(match, "team2")
                results = match.get("matchResults") or []

                if not match_id:
                    row["missing_match_id"] += 1
                else:
                    ids_in_file.append(match_id)

                    if match_id in global_match_ids:
                        global_match_ids[match_id].append(filename)
                    else:
                        global_match_ids[match_id] = [filename]

                if not match_date:
                    row["missing_date"] += 1

                if not home_team:
                    row["missing_home_team"] += 1

                if not away_team:
                    row["missing_away_team"] += 1

                if not results:
                    row["missing_results"] += 1

                for result in results:
                    if isinstance(result, dict):
                        name = result.get("resultName", "UNKNOWN")
                        result_type = result.get("resultTypeID", "UNKNOWN")
                        result_types[(str(name), str(result_type))] += 1

            counts = Counter(ids_in_file)
            row["unique_match_ids"] = len(counts)
            row["duplicate_match_ids"] = sum(
                count - 1 for count in counts.values() if count > 1
            )

            row["result_types"] = "; ".join(
                f"{name} (type {type_id})"
                for name, type_id in sorted(result_types)
            )

            if row["match_count"] != 306:
                row["status"] = "CHECK MATCH COUNT"

            if (
                row["duplicate_match_ids"] > 0
                or row["missing_match_id"] > 0
                or row["missing_date"] > 0
                or row["missing_home_team"] > 0
                or row["missing_away_team"] > 0
            ):
                row["status"] = "DATA ISSUES"

        except Exception as error:
            row["status"] = f"ERROR: {error}"

        audit_rows.append(row)


# Save season-level audit
csv_path = REPORT_DIR / "match_data_quality_report.csv"

with open(csv_path, "w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(file, fieldnames=audit_rows[0].keys())
    writer.writeheader()
    writer.writerows(audit_rows)


# Save result type inventory separately
result_path = REPORT_DIR / "result_type_inventory.csv"

with open(result_path, "w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow(["resultName", "resultTypeID", "occurrences"])

    for (name, type_id), count in sorted(result_types.items()):
        writer.writerow([name, type_id, count])


# Find IDs appearing in more than one file
cross_file_duplicates = {
    match_id: files
    for match_id, files in global_match_ids.items()
    if len(files) > 1
}

print("\n========== MATCH DATA AUDIT ==========")

for row in audit_rows:
    print(
        f"{row['file']}: "
        f"{row['match_count']} matches | "
        f"{row['status']}"
    )

print("\nCross-file duplicate match IDs:", len(cross_file_duplicates))

if cross_file_duplicates:
    for match_id, files in list(cross_file_duplicates.items())[:20]:
        print(match_id, "appears in:", files)

print("\nResult type combinations:")
for (name, type_id), count in sorted(result_types.items()):
    print(f"{name} | Type {type_id} | {count} occurrences")

print("\nReports saved:")
print(csv_path)
print(result_path)
