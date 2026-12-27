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


@task(name="Extract OpenLigaDB data", retries=3)
def extract_task(mode: str):
    logger = get_run_logger()
    logger.info("Starting OpenLigaDB extraction.")

    command = [
        sys.executable,
        "-m",
        "src.extract.fetch_openligadb",
        "--all",
        "--output-root",
        str(RAW_DATA_DIR)
    ]
    if mode == "full":
        command.append("--overwrite")
    else:
        command.append("--incremental")

    execute_command(command)

    logger.info("OpenLigaDB extraction completed.")
    return "SUCCESS"


@task(name="Transform raw data", retries=3)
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


@task(name="Load PostgreSQL data", retries=3)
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


@task(name="Run data quality checks", retries=3)
def data_quality_task(phase="full"):
    logger = get_run_logger()
    logger.info("Starting %s data quality checks.", phase)

    execute_command([
        sys.executable,
        "-m",
        "src.quality.run_dq_checks",
        "--phase",
        phase
    ])

    logger.info("%s data quality checks passed.", phase.title())
    return "SUCCESS"


@task(name="Build Elo ratings", retries=3)
def elo_task():
    execute_command([sys.executable, "-m", "src.models.run_elo"])
    return "SUCCESS"


@task(name="Evaluate Elo model", retries=3)
def evaluate_elo_task():
    execute_command([sys.executable, "-m", "src.models.evaluate_elo"])
    return "SUCCESS"


@task(name="Load Elo evaluation", retries=3)
def load_model_evaluation_task():
    execute_command([sys.executable, "-m", "src.load.load_model_eval"])
    return "SUCCESS"


@task(name="Run season simulations", retries=3)
def simulation_task():
    execute_command([sys.executable, "-m", "src.models.run_simulation"])
    return "SUCCESS"


@task(name="Refresh SQL analytics", retries=3)
def analytics_task():
    execute_command([sys.executable, "-m", "src.analytics.run_sql_analysis"])
    return "SUCCESS"


@flow(name="Bundesliga Match Intelligence ETL")
def bundesliga_etl_flow(mode: str = "incremental", from_raw: bool = False):
    logger = get_run_logger()

    logger.info("Bundesliga ETL pipeline started.")
    logger.info("Loading mode: %s", mode)

    if mode not in ("full", "incremental"):
        raise ValueError("Mode must be full or incremental.")

    if from_raw:
        extraction_status = "SKIPPED_FROM_RAW"
        logger.info("API extraction skipped; rebuilding/refreshing from raw files.")
    else:
        extraction_status = extract_task(mode)

    if extraction_status not in ("SUCCESS", "SKIPPED_FROM_RAW"):
        raise RuntimeError("Extraction failed.")

    transform_status = transform_task()

    if transform_status != "SUCCESS":
        raise RuntimeError("Transformation failed.")

    load_status = load_task(mode)

    if load_status != "SUCCESS":
        raise RuntimeError("PostgreSQL loading failed.")

    core_dq_status = data_quality_task("core")

    if core_dq_status != "SUCCESS":
        raise RuntimeError("Core data quality checks failed.")

    elo_status = elo_task()
    evaluation_status = evaluate_elo_task()
    model_load_status = load_model_evaluation_task()
    simulation_status = simulation_task()
    analytics_status = analytics_task()

    dq_status = data_quality_task("full")

    logger.info("BUNDESLIGA ETL PIPELINE COMPLETED SUCCESSFULLY.")

    return {
        "status": "SUCCESS",
        "mode": mode,
        "extraction": extraction_status,
        "transformation": transform_status,
        "loading": load_status,
        "core_data_quality": core_dq_status,
        "elo": elo_status,
        "model_evaluation": evaluation_status,
        "model_evaluation_load": model_load_status,
        "simulations": simulation_status,
        "analytics": analytics_status,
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
    parser.add_argument(
        "--from-raw",
        action="store_true",
        help="Skip API extraction and rebuild transformed data from existing raw files.",
    )

    args = parser.parse_args()

    bundesliga_etl_flow(mode=args.mode, from_raw=args.from_raw)


if __name__ == "__main__":
    main()
