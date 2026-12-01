import time
from pathlib import Path
import pyarrow.parquet as pq
from huggingface_hub import HfApi, snapshot_download
from src.utils.config import load_config, get_path
from src.utils.logger import get_logger
from src.database.connection import database_session
from src.database.metadata import (
    utc_now,
    start_load_run,
    finish_load_run,
    is_version_loaded
)


logger = get_logger(__name__)

SOURCE_NAME = "cars"

CAR_COLUMNS = [
    "id",
    "source_site",
    "seller_country",
    "make",
    "model",
    "model_group",
    "version",
    "price_eur",
    "previous_price_eur",
    "price_drop_eur",
    "price_evaluation",
    "mileage_km",
    "first_registration",
    "reg_year",
    "power_hp",
    "fuel",
    "transmission",
    "body_type",
    "color",
    "seller_city",
    "accident_free",
    "first_seen_at",
    "delisted_at",
    "days_on_market"
]


def execute_with_retry(
    operation,
    max_retries: int,
    retry_delay: int
):
    """Execute an operation with retry attempts."""

    for attempt in range(1, max_retries + 1):
        try:
            return operation()

        except Exception as error:
            logger.warning(
                "Attempt %d/%d failed: %s",
                attempt,
                max_retries,
                error
            )

            if attempt == max_retries:
                raise

            time.sleep(retry_delay)


def get_dataset_version(config: dict) -> str:
    """Get the current dataset commit SHA."""

    api = HfApi()

    dataset_info = execute_with_retry(
        lambda: api.dataset_info(
            repo_id=config["dataset_id"],
            revision=config["revision"]
        ),
        max_retries=config["max_retries"],
        retry_delay=config["retry_delay"]
    )

    if not dataset_info.sha:
        raise RuntimeError(
            "Dataset version could not be determined"
        )

    return dataset_info.sha


def download_dataset(
    config: dict,
    bronze_path: Path,
    source_version: str
) -> list[Path]:
    """Download a specific dataset version."""

    download_path = (
        bronze_path / SOURCE_NAME / source_version
    )

    download_path.mkdir(
        parents=True,
        exist_ok=True
    )

    logger.info(
        "Downloading dataset version %s",
        source_version
    )

    execute_with_retry(
        lambda: snapshot_download(
            repo_id=config["dataset_id"],
            repo_type="dataset",
            revision=source_version,
            local_dir=download_path,
            allow_patterns=[
                f"*.{config['file_format']}"
            ]
        ),
        max_retries=config["max_retries"],
        retry_delay=config["retry_delay"]
    )

    files = sorted(
        download_path.rglob(
            f"*.{config['file_format']}"
        )
    )

    if not files:
        raise FileNotFoundError(
            "No dataset files found"
        )

    logger.info(
        "Found %d dataset files",
        len(files)
    )

    return files


def insert_cars(
    connection,
    files: list[Path],
    load_id: int,
    batch_size: int
) -> dict:
    """Insert new car records into Bronze."""

    rows_received = 0
    rows_inserted = 0

    loaded_at = utc_now()

    columns = CAR_COLUMNS + [
        "loaded_at",
        "load_id"
    ]

    placeholders = ", ".join(
        ["?"] * len(columns)
    )

    query = f"""
        INSERT INTO bronze_cars (
            {", ".join(columns)}
        )
        VALUES ({placeholders})
        ON CONFLICT (source_site, id)
        DO NOTHING
    """

    for file in files:
        logger.info(
            "Processing file: %s",
            file.name
        )

        parquet_file = pq.ParquetFile(file)

        missing_columns = (
            set(CAR_COLUMNS)
            - set(parquet_file.schema_arrow.names)
        )

        if missing_columns:
            raise ValueError(
                f"Missing columns: {missing_columns}"
            )

        for batch in parquet_file.iter_batches(
            batch_size=batch_size,
            columns=CAR_COLUMNS
        ):
            records = batch.to_pylist()

            values = [
                tuple(
                    record[column]
                    for column in CAR_COLUMNS
                ) + (loaded_at, load_id)
                for record in records
            ]

            before = connection.total_changes

            connection.executemany(
                query,
                values
            )

            inserted = (
                connection.total_changes - before
            )

            rows_received += len(values)
            rows_inserted += inserted

            logger.debug(
                "Batch: received=%d, inserted=%d",
                len(values),
                inserted
            )

        logger.info(
            "Total processed: %d records",
            rows_received
        )

    return {
        "rows_received": rows_received,
        "rows_inserted": rows_inserted,
        "rows_updated": 0,
        "rows_skipped": (
            rows_received - rows_inserted
        )
    }


def load_cars(run_id: int) -> dict:
    """Execute car dataset ingestion."""

    config = load_config()
    source_config = config["sources"]["cars"]

    bronze_path = get_path(
        config["paths"]["bronze"]
    )

    load_id = start_load_run(
        run_id,
        SOURCE_NAME
    )

    source_version = None

    try:
        logger.info("Starting car data ingestion")

        source_version = get_dataset_version(
            source_config
        )

        logger.info(
            "Dataset version: %s",
            source_version
        )

        # Skip previously loaded version
        if is_version_loaded(
            SOURCE_NAME,
            source_version
        ):
            logger.info(
                "Dataset version already loaded"
            )

            finish_load_run(
                load_id=load_id,
                status="skipped",
                source_version=source_version
            )

            return {
                "status": "skipped",
                "rows_received": 0,
                "rows_inserted": 0,
                "rows_updated": 0,
                "rows_skipped": 0
            }

        # Download source files
        files = download_dataset(
            source_config,
            bronze_path,
            source_version
        )

        # Insert records and register success
        with database_session() as connection:
            stats = insert_cars(
                connection=connection,
                files=files,
                load_id=load_id,
                batch_size=source_config["batch_size"]
            )

            finish_load_run(
                load_id=load_id,
                status="success",
                source_version=source_version,
                connection=connection,
                **stats
            )

        logger.info(
            "Car ingestion completed: "
            "received=%d, inserted=%d, skipped=%d",
            stats["rows_received"],
            stats["rows_inserted"],
            stats["rows_skipped"]
        )

        return {
            "status": "success",
            **stats
        }

    except Exception as error:
        logger.exception(
            "Car data ingestion failed"
        )

        finish_load_run(
            load_id=load_id,
            status="failed",
            source_version=source_version,
            error_message=str(error)
        )

        raise
