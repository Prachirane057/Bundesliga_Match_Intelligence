import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

from src.quality.goal_placeholder_staging import (
    APPROVED_PLACEHOLDER_IDS,
    EXPECTED_ROW_COUNTS,
    MANIFEST_NAME,
    _validate_goal_frames,
    validate_goal_placeholder_stage,
    validate_transformation_frames,
    write_goal_placeholder_stage,
)


def _goal_frames():
    goal_columns = [
        "goal_id",
        "match_id",
        "minute",
        "scorer_id",
        "scorer_name",
        "score_home_after",
        "score_away_after",
        "scoring_team_id",
        "is_penalty",
        "is_own_goal",
        "is_overtime",
        "comment",
    ]
    valid_goals = []
    for index in range(41):
        valid_goals.append({
            "goal_id": 200000 + index,
            "match_id": 300000 + index,
            "minute": 30,
            "scorer_id": 400000 + index,
            "scorer_name": "Scorer",
            "score_home_after": 0,
            "score_away_after": 0,
            "scoring_team_id": None,
            "is_penalty": False,
            "is_own_goal": False,
            "is_overtime": False,
            "comment": None,
        })
    for index in range(27929 - len(valid_goals)):
        valid_goals.append({
            "goal_id": 500000 + index,
            "match_id": 600000 + index,
            "minute": 30,
            "scorer_id": 700000 + index,
            "scorer_name": "Scorer",
            "score_home_after": 0,
            "score_away_after": 1,
            "scoring_team_id": None,
            "is_penalty": False,
            "is_own_goal": False,
            "is_overtime": False,
            "comment": None,
        })
    rejected = [
        {
            "source_file": "raw.json",
            "match_id": 1,
            "goal_id": goal_id,
            "reason": (
                "Incomplete API placeholder: empty 0-0 score "
                "and no event metadata"
            ),
            "raw_goal": "{}",
        }
        for goal_id in sorted(APPROVED_PLACEHOLDER_IDS)
    ]
    rejected.append({
        "source_file": "raw.json",
        "match_id": 2,
        "goal_id": 4140,
        "reason": (
            "Incomplete API placeholder: no score, minute, scorer or "
            "scoring team"
        ),
        "raw_goal": "{}",
    })

    frames = {
        "goals": pd.DataFrame(valid_goals, columns=goal_columns),
        "rejected_goals": pd.DataFrame(rejected),
    }
    for filename, count in EXPECTED_ROW_COUNTS.items():
        name = Path(filename).stem
        if name not in frames:
            frames[name] = pd.DataFrame({"row_id": range(count)})
    return frames


@pytest.fixture(scope="module")
def valid_stage(tmp_path_factory):
    root = tmp_path_factory.mktemp("goal-stage-root")
    output = root / "valid-run"
    write_goal_placeholder_stage(
        _goal_frames(),
        output,
        staging_root=root,
    )
    return output, root


def test_approved_candidate_set_has_exactly_53_unique_ids():
    assert len(APPROVED_PLACEHOLDER_IDS) == 53
    assert len(set(APPROVED_PLACEHOLDER_IDS)) == 53
    assert 4140 not in APPROVED_PLACEHOLDER_IDS


def test_staging_manifest_and_metadata_events_validate(valid_stage):
    stage, root = valid_stage
    result = validate_goal_placeholder_stage(stage, staging_root=root)

    assert result["validation_summary"]["empty_zero_zero_placeholder_count"] == 53
    assert result["validation_summary"]["preserved_metadata_zero_zero_count"] == 41
    assert result["validation_summary"]["separate_null_score_ids"] == [4140]


def test_candidate_id_mismatch_is_rejected():
    frames = _goal_frames()
    frames["rejected_goals"].loc[
        frames["rejected_goals"].index[0], "goal_id"
    ] = 999999

    with pytest.raises(ValueError, match="IDs differ"):
        validate_transformation_frames(frames)


def _copy_stage_with_retargeted_manifest(stage, copied):
    shutil.copytree(stage, copied)
    manifest_path = copied / MANIFEST_NAME
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["staging_path"] = str(copied.resolve())
    return manifest_path, manifest


def test_missing_staging_directory_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="must be a direct child"):
        validate_goal_placeholder_stage(tmp_path / "missing")


def test_failed_stage_write_keeps_partial_files_without_success_manifest(
    tmp_path,
    monkeypatch,
):
    root = tmp_path / "stage-root"
    output = root / "interrupted-run"
    root.mkdir()
    original_to_csv = pd.DataFrame.to_csv

    def fail_on_matches(self, path_or_buf=None, *args, **kwargs):
        if Path(path_or_buf).name == "matches.csv":
            raise OSError("simulated interrupted write")
        return original_to_csv(self, path_or_buf, *args, **kwargs)

    monkeypatch.setattr(pd.DataFrame, "to_csv", fail_on_matches)

    with pytest.raises(OSError, match="simulated interrupted write"):
        write_goal_placeholder_stage(
            _goal_frames(),
            output,
            staging_root=root,
        )

    assert output.is_dir()
    assert not (output / MANIFEST_NAME).exists()
    assert (output / "leagues.csv").is_file()


def test_missing_manifest_is_rejected(valid_stage, tmp_path):
    stage, _ = valid_stage
    copied = tmp_path / "missing-manifest"
    shutil.copytree(stage, copied)
    (copied / MANIFEST_NAME).unlink()

    with pytest.raises(ValueError, match="manifest is missing"):
        validate_goal_placeholder_stage(copied, staging_root=tmp_path)


def test_invalid_or_failed_manifest_is_rejected(valid_stage, tmp_path):
    stage, _ = valid_stage
    copied = tmp_path / "failed-manifest"
    manifest_path, manifest = _copy_stage_with_retargeted_manifest(
        stage, copied
    )
    manifest["status"] = "failed"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ValueError, match="does not declare success"):
        validate_goal_placeholder_stage(copied, staging_root=tmp_path)


def test_partial_or_modified_staging_csv_is_rejected(valid_stage, tmp_path):
    stage, _ = valid_stage
    copied = tmp_path / "partial-stage"
    manifest_path, manifest = _copy_stage_with_retargeted_manifest(
        stage, copied
    )
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    (copied / "goals.csv").write_bytes(b"partial")

    with pytest.raises(ValueError, match="modified: goals.csv"):
        validate_goal_placeholder_stage(copied, staging_root=tmp_path)

    (copied / "goals.csv").unlink()
    with pytest.raises(ValueError, match="missing or unexpected"):
        validate_goal_placeholder_stage(copied, staging_root=tmp_path)


def test_stale_processed_directory_is_not_an_allowed_stage():
    repo_processed = Path(__file__).resolve().parents[1] / "data" / "processed"

    with pytest.raises(ValueError, match="direct child"):
        validate_goal_placeholder_stage(repo_processed)


def test_stale_manifest_is_rejected(valid_stage, tmp_path):
    stage, _ = valid_stage
    copied = tmp_path / "stale-stage"
    manifest_path, manifest = _copy_stage_with_retargeted_manifest(
        stage, copied
    )
    manifest["created_at_utc"] = (
        datetime.now(timezone.utc) - timedelta(days=2)
    ).isoformat()
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ValueError, match="stale or future-dated"):
        validate_goal_placeholder_stage(copied, staging_root=tmp_path)


def test_manifest_and_csv_candidate_ids_cannot_be_substituted(valid_stage, tmp_path):
    stage, _ = valid_stage
    copied = tmp_path / "candidate-tamper"
    manifest_path, manifest = _copy_stage_with_retargeted_manifest(
        stage, copied
    )
    manifest["approved_placeholder_ids"] = [1]
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ValueError, match="approved candidate IDs"):
        validate_goal_placeholder_stage(copied, staging_root=tmp_path)


def test_null_score_4140_is_not_an_empty_zero_zero_placeholder():
    frames = _goal_frames()
    summary = _validate_goal_frames(
        frames["goals"],
        frames["rejected_goals"],
    )

    assert summary["separate_null_score_ids"] == [4140]
    assert 4140 not in summary["empty_zero_zero_placeholder_ids"]
