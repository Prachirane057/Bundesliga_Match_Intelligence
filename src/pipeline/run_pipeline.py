import argparse
import subprocess
import sys
from pathlib import Path

from prefect import flow, task
from prefect.logging import get_run_logger


PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"


def execute_command(command):
    logger = get_run_logger()

    logger.info("Executing: %s", " ".join(command))

    result = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace"
    )

    if result.stdout:
        logger.info("\n%s", result.stdout)

    if result.stderr:
        logger.info("\n%s", result.stderr)

    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed with exit code {result.returncode}: "
            f"{' '.join(command)}\n{result.stderr}"
        )

    return result.stdout


@task(name="Extract OpenLigaDB data", retries=0)
def extract_task():
    logger = get_run_logger()
    logger.info("Starting OpenLigaDB extraction.")

    execute_command([
        sys.executable,
        "-m",
        "src.extract.fetch_openligadb",
        "--all",
        "--skip-existing",
        "--output-root",
        str(RAW_DATA_DIR)
    ])

    logger.info("OpenLigaDB extraction completed.")
    return "SUCCESS"


@task(name="Transform raw data", retries=0)
def transform_task():
    logger = get_run_logger()
    logger.info("Starting transformation.")

    execute_command([
        sys.executable,
        "-m",
        "src.transform.run_transform"
    ])

    logger.info("Transformation completed.")
    return "SUCCESS"


@task(name="Load PostgreSQL data", retries=0)
def load_task(mode: str):
    logger = get_run_logger()
    logger.info("Starting PostgreSQL %s loading.", mode)

    execute_command([
        sys.executable,
        "-m",
        "src.load.load_data",
        "--mode",
        mode
    ])

    logger.info("PostgreSQL loading completed.")
    return "SUCCESS"


@task(name="Run data quality checks", retries=0)
def data_quality_task():
    logger = get_run_logger()
    logger.info("Starting database quality checks.")

    execute_command([
        sys.executable,
        "-m",
        "src.quality.run_dq_checks"
    ])

    logger.info("All blocking data quality checks passed.")
    return "SUCCESS"


@flow(name="Bundesliga Match Intelligence ETL")
def bundesliga_etl_flow(mode: str = "incremental"):
    logger = get_run_logger()

    logger.info("Bundesliga ETL pipeline started.")
    logger.info("Loading mode: %s", mode)

    if mode not in ("full", "incremental"):
        raise ValueError("Mode must be full or incremental.")

    extraction_status = extract_task()

    if extraction_status != "SUCCESS":
        raise RuntimeError("Extraction failed.")

    transform_status = transform_task()

    if transform_status != "SUCCESS":
        raise RuntimeError("Transformation failed.")

    load_status = load_task(mode)

    if load_status != "SUCCESS":
        raise RuntimeError("PostgreSQL loading failed.")

    dq_status = data_quality_task()

    if dq_status != "SUCCESS":
        raise RuntimeError("Data quality checks failed.")

    logger.info("BUNDESLIGA ETL PIPELINE COMPLETED SUCCESSFULLY.")

    return {
        "status": "SUCCESS",
        "mode": mode,
        "extraction": extraction_status,
        "transformation": transform_status,
        "loading": load_status,
        "data_quality": dq_status
    }


def main():
    parser = argparse.ArgumentParser(
        description="Bundesliga Match Intelligence Prefect Pipeline"
    )

    parser.add_argument(
        "--mode",
        choices=["full", "incremental"],
        default="incremental"
    )

    args = parser.parse_args()

    bundesliga_etl_flow(mode=args.mode)


if __name__ == "__main__":
    main()
