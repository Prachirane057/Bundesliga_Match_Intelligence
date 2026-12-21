from collections import Counter, defaultdict

from src.transform.common import (
    get_match_files,
    load_json_file
)


counts = Counter()
examples = defaultdict(list)
fallback_fulltime = 0
fallback_halftime = 0

for file_path in get_match_files():

    matches = load_json_file(file_path)

    for match in matches:

        for result in match.get("matchResults") or []:

            key = (
                result.get("resultTypeKind"),
                result.get("resultTypeID"),
                result.get("resultName")
            )

            counts[key] += 1

            if len(examples[key]) < 3:
                examples[key].append(match.get("matchID"))

        results = match.get("matchResults") or []

        if not any(
            r.get("resultTypeKind") == "After90Minutes"
            for r in results
        ):
            if any(
                str(r.get("resultName") or "").strip().casefold()
                == "endergebnis"
                for r in results
            ):
                fallback_fulltime += 1

        if not any(
            r.get("resultTypeKind") == "HalfTime"
            for r in results
        ):
            if any(
                str(r.get("resultName") or "").strip().casefold()
                in ("halbzeit", "halbzeitergebnis")
                for r in results
            ):
                fallback_halftime += 1


print("\n========== RESULT TYPE AUDIT ==========\n")

for key, count in counts.most_common():

    print(
        f"Kind: {key[0]} | ID: {key[1]} | "
        f"Name: {key[2]} | Count: {count} | "
        f"Examples: {examples[key]}"
    )

print("\nDistinct result types:", len(counts))
print("Full-time fallback records:", fallback_fulltime)
print("Half-time fallback records:", fallback_halftime)
