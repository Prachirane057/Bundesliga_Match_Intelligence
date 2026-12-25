import hashlib
import json
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path

import pandas as pd

from src.quality.goal_placeholders import (
    has_meaningful_goal_metadata,
    is_empty_zero_zero_placeholder,
)
from src.transform.common import get_match_files, get_standings_files


STAGING_ROOT = Path.home() / "Bundesliga_goal_cleanup_backups"
MANIFEST_NAME = "goal-placeholder-remediation-manifest.json"
MANIFEST_VERSION = 1
MAX_STAGE_AGE = timedelta(hours=24)

APPROVED_PLACEHOLDER_IDS = frozenset({
    4159, 9146, 9322, 15822, 19256, 26672, 26899, 27053, 27054,
    27220, 27251, 27255, 31566, 53702, 56054, 56387, 56661, 57290,
    57384, 57387, 57770, 58961, 59556, 59836, 59838, 62236, 63802,
    63960, 64794, 65805, 66222, 70700, 70793, 71300, 73697, 76066,
    77164, 80924, 81881, 82266, 82777, 83620, 102992, 104421,
    104439, 122617, 127379, 127386, 130631, 131828, 135238, 135658,
    138609,
})

EXPECTED_ROW_COUNTS = {
    "leagues.csv": 2,
    "teams.csv": 55,
    "venues.csv": 274,
    "matches.csv": 9792,
    "goals.csv": 27929,
    "standings.csv": 576,
    "rejected_goals.csv": 54,
}

EMPTY_PLACEHOLDER_REASON = (
    "Incomplete API placeholder: empty 0-0 score"
)
MISSING_SCORE_REASON = (
    "Incomplete API placeholder: no score, minute, scorer or scoring team"
)


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _source_fingerprints():
    paths = sorted(get_match_files()) + sorted(get_standings_files())
    return {
        str(path.resolve()): _sha256(path.read_bytes())
        for path in paths
    }


def capture_raw_source_fingerprints():
    return _source_fingerprints()


def _validate_stage_path(stage_dir, staging_root=STAGING_ROOT):
    root = Path(staging_root).resolve()
    stage = Path(stage_dir)

    if not stage.is_absolute():
        raise ValueError("Staging directory must be an absolute path.")
    if stage.is_symlink():
        raise ValueError("Staging directory cannot be a symbolic link.")

    resolved = stage.resolve()
    if resolved.parent != root:
        raise ValueError(
            f"Staging directory must be a direct child of {root}."
        )
    if not resolved.name:
        raise ValueError("Staging directory must name a unique run.")

    return resolved


def validate_new_stage_path(stage_dir, staging_root=STAGING_ROOT):
    stage = _validate_stage_path(stage_dir, staging_root)
    if stage.exists():
        raise FileExistsError(
            f"Refusing to overwrite an existing staging run: {stage}"
        )
    return stage


def _frame_from_bytes(data):
    return pd.read_csv(BytesIO(data))


def _validate_goal_frames(goals, rejected):
    if "goal_id" not in goals or "goal_id" not in rejected:
        raise ValueError("Goal CSVs must contain goal_id.")

    if goals["goal_id"].isna().any() or rejected["goal_id"].isna().any():
        raise ValueError("Goal CSVs cannot contain null goal IDs.")
    if goals["goal_id"].duplicated().any():
        raise ValueError("Valid goal IDs must be unique.")
    if rejected["goal_id"].duplicated().any():
        raise ValueError("Rejected goal IDs must be unique.")

    empty_rows = rejected[
        rejected["reason"].astype(str).str.startswith(
            EMPTY_PLACEHOLDER_REASON
        )
    ]
    missing_score_rows = rejected[
        rejected["reason"].astype(str).str.startswith(MISSING_SCORE_REASON)
    ]

    empty_ids = set(empty_rows["goal_id"].astype(int))
    missing_score_ids = set(missing_score_rows["goal_id"].astype(int))
    if empty_ids != APPROVED_PLACEHOLDER_IDS:
        raise ValueError(
            "Staged empty-placeholder IDs differ from the approved set. "
            f"Missing: {sorted(APPROVED_PLACEHOLDER_IDS - empty_ids)}; "
            f"extra: {sorted(empty_ids - APPROVED_PLACEHOLDER_IDS)}"
        )
    if len(empty_rows) != len(APPROVED_PLACEHOLDER_IDS):
        raise ValueError("Staged placeholder IDs contain duplicates.")
    if missing_score_ids != {4140} or len(missing_score_rows) != 1:
        raise ValueError(
            "ID 4140 must be the sole separately classified null-score "
            "rejection."
        )
    if set(goals["goal_id"].astype(int)) & (
        APPROVED_PLACEHOLDER_IDS | {4140}
    ):
        raise ValueError("Rejected goal IDs must not appear in goals.csv.")

    if not {"score_home_after", "score_away_after"}.issubset(goals.columns):
        raise ValueError("goals.csv must include both score-after columns.")

    preserved_zero_zero = 0
    for row in goals.itertuples(index=False):
        if is_empty_zero_zero_placeholder(
            row.score_home_after,
            row.score_away_after,
            row.minute,
            row.scorer_id,
            row.scorer_name,
            row.scoring_team_id,
            row.is_penalty,
            row.is_own_goal,
            row.is_overtime,
            row.comment,
        ):
            raise ValueError(
                f"Empty 0-0 placeholder {row.goal_id} is in goals.csv."
            )
        if row.score_home_after == 0 and row.score_away_after == 0:
            if has_meaningful_goal_metadata(
                row.minute,
                row.scorer_id,
                row.scorer_name,
                row.scoring_team_id,
                row.is_penalty,
                row.is_own_goal,
                row.is_overtime,
                row.comment,
            ):
                preserved_zero_zero += 1

    if preserved_zero_zero != 41:
        raise ValueError(
            "Expected 41 metadata-bearing 0-0 events; "
            f"found {preserved_zero_zero}."
        )

    return {
        "empty_zero_zero_placeholder_count": len(empty_rows),
        "empty_zero_zero_placeholder_ids": sorted(empty_ids),
        "separate_null_score_count": len(missing_score_rows),
        "separate_null_score_ids": sorted(missing_score_ids),
        "preserved_metadata_zero_zero_count": preserved_zero_zero,
    }


def validate_transformation_frames(
    frames,
    expected_row_counts=EXPECTED_ROW_COUNTS,
):
    expected_names = {Path(name).stem for name in expected_row_counts}
    if set(frames) != expected_names:
        raise ValueError(
            "Transformation datasets differ from expected files. "
            f"Expected: {sorted(expected_names)}; got: {sorted(frames)}"
        )

    for filename, expected_count in expected_row_counts.items():
        frame = frames[Path(filename).stem]
        if len(frame) != expected_count:
            raise ValueError(
                f"{filename}: expected {expected_count} rows, got {len(frame)}."
            )

    goal_summary = _validate_goal_frames(
        frames["goals"],
        frames["rejected_goals"],
    )
    return {
        "row_counts": {
            filename: len(frames[Path(filename).stem])
            for filename in expected_row_counts
        },
        **goal_summary,
    }


def _read_stage_contents(stage_dir):
    names = set(EXPECTED_ROW_COUNTS) | {MANIFEST_NAME}
    actual_names = {entry.name for entry in stage_dir.iterdir()}
    if actual_names != names:
        raise ValueError(
            "Staging directory has missing or unexpected entries. "
            f"Missing: {sorted(names - actual_names)}; "
            f"extra: {sorted(actual_names - names)}"
        )

    return {
        filename: (stage_dir / filename).read_bytes()
        for filename in EXPECTED_ROW_COUNTS
    }


def validate_goal_placeholder_stage(
    stage_dir,
    staging_root=STAGING_ROOT,
    now=None,
):
    stage = _validate_stage_path(stage_dir, staging_root)
    if not stage.is_dir():
        raise ValueError(f"Staging directory does not exist: {stage}")

    manifest_path = stage / MANIFEST_NAME
    if not manifest_path.is_file():
        raise ValueError(f"Success manifest is missing: {manifest_path}")

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Staging manifest is unreadable: {exc}") from exc

    if manifest.get("manifest_version") != MANIFEST_VERSION:
        raise ValueError("Unsupported staging manifest version.")
    if manifest.get("status") != "success":
        raise ValueError("Staging manifest does not declare success.")
    if Path(manifest.get("staging_path", "")).resolve() != stage:
        raise ValueError("Manifest staging path does not match its directory.")

    try:
        created_at = datetime.fromisoformat(
            manifest["created_at_utc"].replace("Z", "+00:00")
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Manifest timestamp is missing or invalid.") from exc
    if created_at.tzinfo is None:
        raise ValueError("Manifest timestamp must include a timezone.")

    current_time = now or datetime.now(timezone.utc)
    age = current_time - created_at.astimezone(timezone.utc)
    if age < timedelta(minutes=-5) or age > MAX_STAGE_AGE:
        raise ValueError(
            f"Staging output is stale or future-dated; age is {age}."
        )

    if manifest.get("expected_files") != {
        filename: {
            "row_count": count,
            "sha256": manifest.get("expected_files", {}).get(
                filename, {}
            ).get("sha256"),
        }
        for filename, count in EXPECTED_ROW_COUNTS.items()
    }:
        raise ValueError("Manifest expected files or row counts are invalid.")

    if manifest.get("approved_placeholder_ids") != sorted(
        APPROVED_PLACEHOLDER_IDS
    ):
        raise ValueError("Manifest approved candidate IDs are invalid.")
    if manifest.get("source_fingerprints") != _source_fingerprints():
        raise ValueError("Raw source files changed since staging completed.")

    contents = _read_stage_contents(stage)
    for filename, data in contents.items():
        expected_hash = manifest["expected_files"][filename]["sha256"]
        if _sha256(data) != expected_hash:
            raise ValueError(f"Staged file was modified: {filename}")

    frames = {
        Path(filename).stem: _frame_from_bytes(data)
        for filename, data in contents.items()
    }
    summary = validate_transformation_frames(frames)
    if summary != manifest.get("validation_summary"):
        raise ValueError("Staging validation summary does not match manifest.")

    return {
        "path": stage,
        "manifest": manifest,
        "file_contents": contents,
        "frames": frames,
        "validation_summary": summary,
    }


def write_goal_placeholder_stage(
    frames,
    output_dir,
    staging_root=STAGING_ROOT,
    now=None,
    source_fingerprints=None,
):
    stage = validate_new_stage_path(output_dir, staging_root)

    summary = validate_transformation_frames(frames)
    source_fingerprints = source_fingerprints or _source_fingerprints()
    if source_fingerprints != _source_fingerprints():
        raise ValueError("Raw source files changed during transformation.")

    staging_root = Path(staging_root).resolve()
    staging_root.mkdir(parents=True, exist_ok=True)
    stage.mkdir(exist_ok=False)

    expected_files = {}
    staged_contents = {}
    for filename in EXPECTED_ROW_COUNTS:
        frame = frames[Path(filename).stem]
        path = stage / filename
        frame.to_csv(path, index=False, encoding="utf-8-sig")
        data = path.read_bytes()
        staged_contents[filename] = data
        written = _frame_from_bytes(data)
        expected_files[filename] = {
            "row_count": len(written),
            "sha256": _sha256(data),
        }

    if {
        filename: len(_frame_from_bytes(data))
        for filename, data in staged_contents.items()
    } != EXPECTED_ROW_COUNTS:
        raise ValueError("Staged CSV row counts differ from expected counts.")

    staged_frames = {
        Path(filename).stem: _frame_from_bytes(data)
        for filename, data in staged_contents.items()
    }
    if validate_transformation_frames(staged_frames) != summary:
        raise ValueError(
            "Staged CSV content differs from the validated transformation."
        )
    if source_fingerprints != _source_fingerprints():
        raise ValueError("Raw source files changed while writing the stage.")

    manifest = {
        "manifest_version": MANIFEST_VERSION,
        "status": "success",
        "created_at_utc": (now or datetime.now(timezone.utc)).astimezone(
            timezone.utc
        ).isoformat(),
        "staging_path": str(stage),
        "expected_files": expected_files,
        "approved_placeholder_ids": sorted(APPROVED_PLACEHOLDER_IDS),
        "source_fingerprints": source_fingerprints,
        "validation_summary": summary,
    }

    manifest_temp = stage / (MANIFEST_NAME + ".tmp")
    manifest_temp.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest_temp.replace(stage / MANIFEST_NAME)

    return {
        "path": stage,
        "manifest": manifest,
        "validation_summary": summary,
    }
