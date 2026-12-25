from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

import pandas as pd
import pytest
from sqlalchemy import Column, Integer, MetaData, Table, Text
from sqlalchemy.dialects import postgresql

from src.load.load_data import (
    LOAD_CONFIG,
    normalize_for_compare,
    remove_empty_goal_placeholders,
    preview_empty_goal_placeholders,
    records_are_equal,
    record_key_condition,
    upsert_records,
)
from src.quality.goal_placeholders import (
    empty_goal_placeholder_sql,
    has_meaningful_goal_metadata,
    is_empty_zero_zero_placeholder,
)
from src.transform import goal_transform
from src.load import load_data


def _goal(goal_id, **overrides):
    goal = {
        "goalID": goal_id,
        "scoreTeam1": 0,
        "scoreTeam2": 0,
        "matchMinute": None,
        "goalGetterID": 0,
        "goalGetterName": "",
        "scoringTeamId": None,
        "isPenalty": False,
        "isOwnGoal": False,
        "isOvertime": False,
        "comment": None,
    }
    goal.update(overrides)
    return goal


def _transform_goals(monkeypatch, goals):
    monkeypatch.setattr(
        goal_transform,
        "get_match_files",
        lambda: [Path("fixture.json")],
    )
    monkeypatch.setattr(
        goal_transform,
        "load_json_file",
        lambda _: [{"matchID": 100, "goals": goals}],
    )
    return goal_transform.transform_goals()


def test_empty_zero_zero_placeholder_is_rejected(monkeypatch):
    goals, rejected = _transform_goals(monkeypatch, [_goal(1)])

    assert goals.empty
    assert rejected["goal_id"].tolist() == [1]
    assert "empty 0-0 score" in rejected.iloc[0]["reason"]


def test_missing_score_record_remains_separate_from_zero_zero_placeholder(
    monkeypatch,
):
    goals, rejected = _transform_goals(
        monkeypatch,
        [_goal(4140, scoreTeam1=None, scoreTeam2=None)],
    )

    assert goals.empty
    assert rejected["goal_id"].tolist() == [4140]
    assert "no score, minute, scorer or scoring team" in rejected.iloc[0][
        "reason"
    ]
    assert "empty 0-0 score" not in rejected.iloc[0]["reason"]


def test_zero_zero_goal_with_scorer_metadata_is_preserved(monkeypatch):
    goal = _goal(
        2,
        goalGetterID=12,
        goalGetterName="Scorer",
    )

    goals, rejected = _transform_goals(monkeypatch, [goal])

    assert goals["goal_id"].tolist() == [2]
    assert rejected.empty


def test_zero_zero_goal_with_valid_minute_is_preserved(monkeypatch):
    goals, rejected = _transform_goals(
        monkeypatch,
        [_goal(3, matchMinute=17)],
    )

    assert goals["goal_id"].tolist() == [3]
    assert rejected.empty


def test_nonzero_score_goal_is_preserved(monkeypatch):
    goals, rejected = _transform_goals(
        monkeypatch,
        [_goal(4, scoreTeam1=0, scoreTeam2=1)],
    )

    assert goals["goal_id"].tolist() == [4]
    assert rejected.empty


def test_repeated_scorer_minute_events_are_preserved(monkeypatch):
    first = _goal(
        5,
        matchMinute=88,
        goalGetterID=12,
        goalGetterName="Scorer",
    )
    second = _goal(
        6,
        scoreTeam1=1,
        matchMinute=88,
        goalGetterID=12,
        goalGetterName="Scorer",
    )

    goals, rejected = _transform_goals(monkeypatch, [first, second])

    assert goals["goal_id"].tolist() == [5, 6]
    assert rejected.empty


def test_zero_zero_goal_with_other_event_metadata_is_preserved(monkeypatch):
    goals, rejected = _transform_goals(
        monkeypatch,
        [_goal(7, comment="VAR review")],
    )

    assert goals["goal_id"].tolist() == [7]
    assert rejected.empty


class _Result:
    def __init__(self, values):
        self.values = values

    def scalars(self):
        return self

    def all(self):
        return self.values


class _MemoryConnection:
    def __init__(self, goals, rejected_audit):
        self.goals = goals
        self.rejected_audit = rejected_audit
        self.statements = []

    @contextmanager
    def begin(self):
        goals_snapshot = deepcopy(self.goals)
        audit_snapshot = deepcopy(self.rejected_audit)
        try:
            yield self
        except Exception:
            self.goals = goals_snapshot
            self.rejected_audit = audit_snapshot
            raise

    @staticmethod
    def _is_placeholder(goal):
        return is_empty_zero_zero_placeholder(
            goal["score_home_after"],
            goal["score_away_after"],
            goal["minute"],
            goal["scorer_id"],
            goal["scorer_name"],
            goal["scoring_team_id"],
            goal["is_penalty"],
            goal["is_own_goal"],
            goal["is_overtime"],
            goal["comment"],
        )

    def execute(self, statement):
        sql = str(statement)
        if sql.lstrip().startswith("SELECT g.goal_id"):
            self.statements.append("select")
            return _Result(
                sorted(
                    goal["goal_id"]
                    for goal in self.goals
                    if self._is_placeholder(goal)
                )
            )

        if sql.lstrip().startswith("SELECT r.goal_id"):
            self.statements.append("audit_select")
            candidate_ids = {
                goal["goal_id"]
                for goal in self.goals
                if self._is_placeholder(goal)
            }
            return _Result(
                sorted(
                    audit["goal_id"]
                    for audit in self.rejected_audit
                    if audit["goal_id"] in candidate_ids
                    and audit["reason"].startswith(
                        "Incomplete API placeholder: empty 0-0 score"
                    )
                )
            )

        if sql.lstrip().startswith("DELETE FROM fact_goal"):
            self.statements.append("delete")
            deleted = [
                goal["goal_id"]
                for goal in self.goals
                if self._is_placeholder(goal)
            ]
            self.goals = [
                goal for goal in self.goals
                if goal["goal_id"] not in deleted
            ]
            return _Result(sorted(deleted))

        raise AssertionError(f"Unexpected SQL statement: {sql}")


def _db_goal(goal_id, **overrides):
    goal = {
        "goal_id": goal_id,
        "minute": None,
        "scorer_id": None,
        "scorer_name": "",
        "scoring_team_id": None,
        "score_home_after": 0,
        "score_away_after": 0,
        "is_penalty": False,
        "is_own_goal": False,
        "is_overtime": False,
        "comment": None,
    }
    goal.update(overrides)
    return goal


def test_placeholder_cleanup_preview_is_read_only(capsys):
    connection = _MemoryConnection(
        [_db_goal(20)],
        rejected_audit=[{"goal_id": 100, "reason": "existing audit"}],
    )

    assert preview_empty_goal_placeholders(connection) == [20]
    assert connection.statements == ["select"]
    assert len(connection.goals) == 1
    output = capsys.readouterr().out
    assert "Candidate count: 1" in output
    assert "Candidate goal IDs: 20" in output


def test_apply_cli_requires_an_explicit_staging_directory(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        ["load_data", "--apply-goal-placeholder-cleanup"],
    )

    with pytest.raises(SystemExit) as exc_info:
        load_data.main()

    assert exc_info.value.code == 2


def _placeholder_audit(goal_id):
    return {
        "goal_id": goal_id,
        "reason": (
            "Incomplete API placeholder: empty 0-0 score "
            "and no event metadata"
        ),
    }


def test_cleanup_succeeds_when_every_candidate_has_an_audit(capsys):
    candidates = [_db_goal(20), _db_goal(21)]
    audit = [_placeholder_audit(20), _placeholder_audit(21)]
    connection = _MemoryConnection(candidates, audit.copy())

    assert remove_empty_goal_placeholders(connection) == [20, 21]
    assert connection.goals == []
    assert connection.rejected_audit == audit
    assert connection.statements == [
        "select", "audit_select", "delete"
    ]
    assert "Candidate count: 2" in capsys.readouterr().out


def test_cleanup_is_blocked_if_one_candidate_lacks_an_audit(capsys):
    connection = _MemoryConnection(
        [_db_goal(20), _db_goal(21)],
        [_placeholder_audit(20)],
    )

    with pytest.raises(RuntimeError, match="lack matching rejected_goal"):
        remove_empty_goal_placeholders(connection)

    assert [goal["goal_id"] for goal in connection.goals] == [20, 21]
    assert connection.statements == ["select", "audit_select"]
    output = capsys.readouterr().out
    assert "Candidate goal IDs: 20, 21" in output


def test_stale_processed_audit_data_cannot_cause_unaudited_deletion(capsys):
    connection = _MemoryConnection(
        [_db_goal(4159), _db_goal(9146)],
        [{
            "goal_id": 4140,
            "reason": (
                "Incomplete API placeholder: no score, minute, scorer "
                "or scoring team"
            ),
        }],
    )

    with pytest.raises(RuntimeError, match="lack matching rejected_goal"):
        with connection.begin():
            remove_empty_goal_placeholders(connection)

    assert [goal["goal_id"] for goal in connection.goals] == [4159, 9146]
    assert [audit["goal_id"] for audit in connection.rejected_audit] == [4140]
    assert connection.statements == ["select", "audit_select"]
    assert "Candidate count: 2" in capsys.readouterr().out


def test_audit_coverage_failure_rolls_back_related_loader_changes(capsys):
    connection = _MemoryConnection(
        [_db_goal(20), _db_goal(21)],
        [_placeholder_audit(20)],
    )
    initial_audit = deepcopy(connection.rejected_audit)

    with pytest.raises(RuntimeError, match="lack matching rejected_goal"):
        with connection.begin():
            connection.rejected_audit.append(_placeholder_audit(99))
            remove_empty_goal_placeholders(connection)

    assert [goal["goal_id"] for goal in connection.goals] == [20, 21]
    assert connection.rejected_audit == initial_audit
    assert connection.statements == ["select", "audit_select"]
    capsys.readouterr()


def test_cleanup_is_idempotent_and_preserves_other_rows(capsys):
    repeated = _db_goal(
        24,
        minute=88,
        scorer_id=12,
        scorer_name="Scorer",
    )
    valid_rows = [
        _db_goal(21, scorer_id=12, scorer_name="Scorer"),
        _db_goal(22, minute=17),
        _db_goal(23, score_home_after=0, score_away_after=1),
        repeated,
        _db_goal(25, comment="VAR review"),
        _db_goal(26, is_penalty=True),
    ]
    audit = [{"goal_id": 100, "reason": "existing audit"}]
    connection = _MemoryConnection(
        [_db_goal(20), *valid_rows],
        rejected_audit=[_placeholder_audit(20), *audit],
    )

    assert remove_empty_goal_placeholders(connection) == [20]
    assert remove_empty_goal_placeholders(connection) == []
    assert [goal["goal_id"] for goal in connection.goals] == [
        21, 22, 23, 24, 25, 26
    ]
    assert connection.rejected_audit == [_placeholder_audit(20), *audit]
    assert connection.statements == [
        "select", "audit_select", "delete", "select"
    ]
    output = capsys.readouterr().out
    assert "Candidate count: 1" in output
    assert "Candidate count: 0" in output


def test_repeated_rejected_goal_loads_use_goal_id_upsert():
    table = Table(
        "rejected_goal",
        MetaData(),
        Column("goal_id", Integer, primary_key=True),
        Column("reason", Text),
    )

    class _StatementConnection:
        def __init__(self):
            self.statements = []

        def execute(self, statement):
            self.statements.append(
                str(statement.compile(dialect=postgresql.dialect()))
            )

    connection = _StatementConnection()
    record = [{
        "goal_id": 20,
        "reason": "Incomplete API placeholder: empty 0-0 score",
    }]

    rejected_config = next(
        config for config in LOAD_CONFIG
        if config[1] == "rejected_goal"
    )
    assert rejected_config[1:] == ("rejected_goal", ["goal_id"])
    assert upsert_records(connection, table, record, ["goal_id"]) == 1
    assert upsert_records(connection, table, record, ["goal_id"]) == 1
    assert len(connection.statements) == 2
    assert all(
        "ON CONFLICT (goal_id) DO UPDATE" in statement
        for statement in connection.statements
    )


def test_standings_load_uses_composite_primary_key():
    standings_config = next(
        config for config in LOAD_CONFIG
        if config[1] == "table_validation"
    )
    assert standings_config == (
        "standings.csv",
        "table_validation",
        ["league_shortcut", "season_start_year", "team_id"],
    )


def test_composite_key_filter_builds_valid_sql_expression():
    table = Table(
        "table_validation",
        MetaData(),
        Column("league_shortcut", Text),
        Column("season_start_year", Integer),
        Column("team_id", Integer),
    )
    record = {
        "league_shortcut": "bl1",
        "season_start_year": 2024,
        "team_id": 7,
    }

    condition = record_key_condition(
        table,
        record,
        ["league_shortcut", "season_start_year", "team_id"],
    )

    compiled = str(condition.compile(dialect=postgresql.dialect()))
    assert "league_shortcut" in compiled
    assert "season_start_year" in compiled
    assert "team_id" in compiled


def test_normalize_for_compare_handles_naive_and_aware_timestamps():
    naive_utc = datetime(2025, 1, 1, 12, 0)
    aware_plus_two = datetime(
        2025, 1, 1, 14, 0, tzinfo=timezone(timedelta(hours=2))
    )

    assert normalize_for_compare(naive_utc) == naive_utc
    assert normalize_for_compare(aware_plus_two) == naive_utc
    assert records_are_equal(
        {"updated_at": pd.Timestamp(aware_plus_two)},
        {"updated_at": naive_utc},
    )


def test_shared_placeholder_definition_matches_sql_conditions():
    sql_predicate = empty_goal_placeholder_sql("g")
    for sql_condition in (
        "g.minute IS NULL",
        "g.scorer_id IS NULL",
        "NULLIF(BTRIM(g.scorer_name), '') IS NULL",
        "g.scoring_team_id IS NULL",
        "g.score_home_after = 0",
        "g.score_away_after = 0",
        "g.is_penalty IS NOT TRUE",
        "g.is_own_goal IS NOT TRUE",
        "g.is_overtime IS NOT TRUE",
        "NULLIF(BTRIM(g.comment), '') IS NULL",
    ):
        assert sql_condition in sql_predicate

    assert has_meaningful_goal_metadata(
        None, None, "  ", None, False, False, False, "  "
    ) is False
