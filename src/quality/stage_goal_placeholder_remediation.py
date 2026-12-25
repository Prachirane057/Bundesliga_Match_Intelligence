import argparse
from pathlib import Path

from src.quality.goal_placeholder_staging import (
    STAGING_ROOT,
    capture_raw_source_fingerprints,
    validate_new_stage_path,
    write_goal_placeholder_stage,
)
from src.transform.run_transform import build_datasets


def main():
    parser = argparse.ArgumentParser(
        description="Build persistent, validated goal-placeholder staging output."
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help=(
            "New, unique directory directly under "
            f"{STAGING_ROOT}."
        ),
    )
    args = parser.parse_args()

    validate_new_stage_path(args.output_dir)
    source_fingerprints = capture_raw_source_fingerprints()
    datasets = build_datasets(write_attendance_report=False)
    stage = write_goal_placeholder_stage(
        datasets,
        args.output_dir,
        staging_root=STAGING_ROOT,
        source_fingerprints=source_fingerprints,
    )

    print(f"Staging completed successfully: {stage['path']}")
    print(f"Manifest: {stage['path'] / 'goal-placeholder-remediation-manifest.json'}")
    print(f"Validation: {stage['validation_summary']}")


if __name__ == "__main__":
    main()
