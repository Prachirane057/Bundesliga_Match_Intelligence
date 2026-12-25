# Query Performance — EXPLAIN ANALYZE (Before / After Indexes)

Baseline ("BEFORE") was measured in a read-only transaction with `enable_indexscan`, `enable_bitmapscan`, and `enable_indexonlyscan` set to `off`, simulating the pre-index sequential-scan plan without altering production indexes. "AFTER" restores the session defaults and uses the indexes from `sql/02_indexes.sql` and `sql/04_model_evaluation.sql`. All statements use `EXPLAIN (ANALYZE, BUFFERS)`.

| Query | Before | After | Improvement | Index used after |
| --- | ---: | ---: | ---: | --- |
| A · Time Machine filter (`fact_match` league/season/matchday) | 2.709–3.084 ms, 223 shared buffers, `Seq Scan` | 0.224–0.259 ms, 10 shared buffers, `Index Scan` | ~12x faster, 22x fewer buffers | `idx_match_league_season_matchday` |
| B · Goal lookup by match (`fact_goal` join via `fact_match`) | 14.510 ms, `Seq Scan on fact_goal` (27,929 rows) | 3.988 ms, `Bitmap Heap Scan on fact_match` (306 rows) | ~3.6x faster | `idx_match_league_season_matchday`, `idx_goal_match` |
| C · Simulation trajectory (`sim_results` league/season) | 0.528 ms, `Seq Scan` | 0.104 ms, `Bitmap Heap Scan` | ~5x faster | `idx_sim_league_season_snapshot` |

## Query A — full plans

Before (indexes disabled):

```text
Aggregate  (cost=394.59..394.60 rows=1 width=8) (actual time=3.031..3.032 rows=1.00 loops=1)
  Buffers: shared hit=223
  ->  Seq Scan on fact_match  (cost=0.00..394.36 rows=90 width=0) (actual time=0.537..3.013 rows=90.00 loops=1)
        Filter: (is_finished AND (matchday <= 10) AND ((league_shortcut)::text = 'bl1'::text) AND (season_start_year = 2024))
        Rows Removed by Filter: 9702
        Buffers: shared hit=223
Planning:
  Buffers: shared hit=177
Planning Time: 8.482 ms
Execution Time: 3.084 ms
```

After (`idx_match_league_season_matchday`):

```text
Aggregate  (cost=141.16..141.17 rows=1 width=8) (actual time=0.221..0.221 rows=1.00 loops=1)
  Buffers: shared hit=10
  ->  Index Scan using idx_match_league_season_matchday on fact_match  (cost=0.29..140.94 rows=90 width=0) (actual time=0.180..0.211 rows=90.00 loops=1)
        Index Cond: (((league_shortcut)::text = 'bl1'::text) AND (season_start_year = 2024) AND (matchday <= 10))
        Filter: is_finished
        Index Searches: 1
        Buffers: shared hit=10
Planning Time: 0.316 ms
Execution Time: 0.259 ms
```

## Reproduce

Run `EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)` on the queries in `sql/analysis_queries.sql` (Q01–Q10) and `sql/05_analysis_queries.sql` (Q11–Q18). For a safe before/after comparison without DDL changes, wrap the "before" statement in `BEGIN; SET LOCAL enable_indexscan = off; SET LOCAL enable_bitmapscan = off; SET LOCAL enable_indexonlyscan = off; ... ROLLBACK;`.
