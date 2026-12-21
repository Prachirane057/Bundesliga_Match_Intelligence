from sqlalchemy import text
from src.db import engine


def main():
    print("\n========== ELO DATABASE VERIFICATION ==========\n")

    with engine.connect() as connection:

        # 1. Total Elo records
        summary = connection.execute(text("""
            SELECT
                COUNT(*) AS total_rows,
                COUNT(DISTINCT match_id) AS unique_matches,
                COUNT(DISTINCT team_id) AS unique_teams,
                COUNT(*) FILTER (
                    WHERE rating_before IS NULL
                       OR rating_after IS NULL
                       OR k_factor IS NULL
                ) AS null_records,
                MIN(rating_before) AS min_rating,
                MAX(rating_after) AS max_rating
            FROM elo_rating;
        """)).mappings().one()

        print(f"Total Elo rows       : {summary['total_rows']:,}")
        print(f"Unique matches       : {summary['unique_matches']:,}")
        print(f"Unique teams         : {summary['unique_teams']:,}")
        print(f"Null records         : {summary['null_records']}")
        print(f"Minimum rating       : {summary['min_rating']}")
        print(f"Maximum rating       : {summary['max_rating']}")

        # 2. Every match should have exactly two team records
        wrong_pairs = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT match_id
                FROM elo_rating
                GROUP BY match_id
                HAVING COUNT(*) <> 2
            ) AS invalid_matches;
        """)).scalar_one()

        print(f"\nMatches without exactly 2 Elo rows: {wrong_pairs}")

        # 3. Check duplicate team-match combinations
        duplicates = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT match_id, team_id
                FROM elo_rating
                GROUP BY match_id, team_id
                HAVING COUNT(*) > 1
            ) AS duplicate_pairs;
        """)).scalar_one()

        print(f"Duplicate match-team pairs        : {duplicates}")

        # 4. Check whether rating changes are zero-sum per match
        zero_sum_errors = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT match_id
                FROM elo_rating
                GROUP BY match_id
                HAVING ABS(SUM(rating_after - rating_before)) > 0.000001
            ) AS invalid_updates;
        """)).scalar_one()

        print(f"Non-zero-sum match updates        : {zero_sum_errors}")

        # 5. Check invalid K factors
        invalid_k = connection.execute(text("""
            SELECT COUNT(*)
            FROM elo_rating
            WHERE k_factor IS NULL OR k_factor <= 0;
        """)).scalar_one()

        print(f"Invalid K-factor records          : {invalid_k}")

        # 6. Final checks
        checks = [
            ("Expected Elo row count", summary["total_rows"] == 19584),
            ("Expected match count", summary["unique_matches"] == 9792),
            ("No null Elo values", summary["null_records"] == 0),
            ("Exactly two rows per match", wrong_pairs == 0),
            ("No duplicate match-team pairs", duplicates == 0),
            ("Zero-sum rating updates", zero_sum_errors == 0),
            ("Valid K-factors", invalid_k == 0),
        ]

        print("\n========== CHECK RESULTS ==========")

        for name, passed in checks:
            print(f"{'PASS' if passed else 'FAIL'}: {name}")

        if all(passed for _, passed in checks):
            print("\nALL ELO DATABASE CHECKS PASSED.")
        else:
            print("\nSOME ELO CHECKS FAILED. Share the output before proceeding.")


if __name__ == "__main__":
    main()
