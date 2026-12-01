
import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import requests
from src.utils.config import load_config, get_path
from src.utils.logger import get_logger
from src.utils.retry import execute_with_retry
from src.database.connection import database_session
from src.database.metadata import (
    utc_now,
    start_load_run,
    finish_load_run
)


logger = get_logger(__name__)

SOURCE_NAME = "exchange_rates"


def get_last_loaded_date(
    base_currency: str,
    currencies: list[str]
) -> date | None:
    """Get the latest common loaded date."""

    placeholders = ", ".join(
        ["?"] * len(currencies)
    )

    query = f"""
        SELECT
            quote_currency,
            MAX(rate_date) AS last_date
        FROM bronze_exchange_rates
        WHERE base_currency = ?
          AND quote_currency IN ({placeholders})
        GROUP BY quote_currency
    """

    with database_session() as connection:
        rows = connection.execute(
            query,
            (base_currency, *currencies)
        ).fetchall()

    if len(rows) != len(currencies):
        return None

    return min(
        date.fromisoformat(row["last_date"])
        for row in rows
    )


def get_load_period(
    config: dict
) -> tuple[date, date]:
    """Determine the incremental load period."""

    initial_date = date.fromisoformat(
        config["start_date"]
    )

    last_date = get_last_loaded_date(
        config["base_currency"],
        config["currencies"]
    )

    if last_date is None:
        start_date = initial_date

    else:
        start_date = max(
            initial_date,
            last_date - timedelta(
                days=config["overlap_days"]
            )
        )

    end_date = datetime.now(
        timezone.utc
    ).date()

    return start_date, end_date


def fetch_exchange_rates(
    config: dict,
    start_date: date,
    end_date: date
) -> dict:
    """Request historical exchange rates."""

    url = (
        f"{config['base_url']}/"
        f"{start_date.isoformat()}.."
        f"{end_date.isoformat()}"
    )

    params = {
        "base": config["base_currency"],
        "symbols": ",".join(
            config["currencies"]
        )
    }

    def request_data():
        response = requests.get(
            url,
            params=params,
            timeout=config["timeout"]
        )

        response.raise_for_status()

        data = response.json()

        if not isinstance(data.get("rates"), dict):
            raise ValueError(
                "Invalid API response structure"
            )

        if data.get("base") != config["base_currency"]:
            raise ValueError(
                "Unexpected base currency"
            )

        return data

    logger.info(
        "Requesting exchange rates: %s - %s",
        start_date,
        end_date
    )

    return execute_with_retry(
        request_data,
        max_retries=config["max_retries"],
        retry_delay=config["retry_delay"]
    )


def save_raw_data(
    data: dict,
    bronze_path: Path,
    load_id: int,
    start_date: date,
    end_date: date
) -> Path:
    """Save the API response to Bronze."""

    output_dir = bronze_path / SOURCE_NAME

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    filename = (
        f"rates_{start_date}_{end_date}"
        f"_load_{load_id}.json"
    )

    output_path = output_dir / filename

    with output_path.open(
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=2
        )

    logger.info(
        "Raw API response saved: %s",
        output_path
    )

    return output_path


def transform_response(
    data: dict,
    config: dict
) -> list[tuple]:
    """Convert API response to database records."""

    records = []

    base_currency = data["base"]

    expected_currencies = set(
        config["currencies"]
    )

    for rate_date, rates in data["rates"].items():

        date.fromisoformat(rate_date)

        if not isinstance(rates, dict):
            raise ValueError(
                f"Invalid rates for {rate_date}"
            )

        missing = expected_currencies - set(rates)

        if missing:
            raise ValueError(
                f"Missing currencies on {rate_date}: "
                f"{missing}"
            )

        for quote_currency, rate in rates.items():

            if quote_currency not in expected_currencies:
                continue

            rate = float(rate)

            if not math.isfinite(rate) or rate <= 0:
                raise ValueError(
                    f"Invalid exchange rate: "
                    f"{rate_date}, {quote_currency}"
                )

            records.append((
                rate_date,
                base_currency,
                quote_currency,
                rate
            ))

    return records


def insert_exchange_rates(
    connection,
    records: list[tuple],
    load_id: int
) -> dict:
    """Insert new rates and update changed rates."""

    rows_inserted = 0
    rows_updated = 0
    rows_skipped = 0

    loaded_at = utc_now()

    select_query = """
        SELECT rate
        FROM bronze_exchange_rates
        WHERE rate_date = ?
          AND base_currency = ?
          AND quote_currency = ?
    """

    upsert_query = """
        INSERT INTO bronze_exchange_rates (
            rate_date,
            base_currency,
            quote_currency,
            rate,
            loaded_at,
            load_id
        )
        VALUES (?, ?, ?, ?, ?, ?)

        ON CONFLICT (
            rate_date,
            base_currency,
            quote_currency
        )
        DO UPDATE SET
            rate = excluded.rate,
            loaded_at = excluded.loaded_at,
            load_id = excluded.load_id

        WHERE bronze_exchange_rates.rate
              IS NOT excluded.rate
    """

    for record in records:

        rate_date, base, quote, rate = record

        existing = connection.execute(
            select_query,
            (rate_date, base, quote)
        ).fetchone()

        if existing is None:
            rows_inserted += 1

        elif existing["rate"] != rate:
            rows_updated += 1

        else:
            rows_skipped += 1
            continue

        connection.execute(
            upsert_query,
            (*record, loaded_at, load_id)
        )

    return {
        "rows_received": len(records),
        "rows_inserted": rows_inserted,
        "rows_updated": rows_updated,
        "rows_skipped": rows_skipped
    }


def load_exchange_rates(run_id: int) -> dict:
    """Execute exchange rate ingestion."""

    config = load_config()

    source_config = config["sources"]["exchange_rates"]

    bronze_path = get_path(
        config["paths"]["bronze"]
    )

    load_id = start_load_run(
        run_id,
        SOURCE_NAME
    )

    source_version = None

    try:
        logger.info(
            "Starting exchange rate ingestion"
        )

        start_date, end_date = get_load_period(
            source_config
        )

        source_version = (
            f"{start_date}..{end_date}"
        )

        data = fetch_exchange_rates(
            source_config,
            start_date,
            end_date
        )

        save_raw_data(
            data=data,
            bronze_path=bronze_path,
            load_id=load_id,
            start_date=start_date,
            end_date=end_date
        )

        records = transform_response(
            data,
            source_config
        )

        with database_session() as connection:

            stats = insert_exchange_rates(
                connection=connection,
                records=records,
                load_id=load_id
            )

            finish_load_run(
                load_id=load_id,
                status="success",
                source_version=source_version,
                connection=connection,
                **stats
            )

        logger.info(
            "Exchange rate ingestion completed: "
            "received=%d, inserted=%d, "
            "updated=%d, skipped=%d",
            stats["rows_received"],
            stats["rows_inserted"],
            stats["rows_updated"],
            stats["rows_skipped"]
        )

        return {
            "status": "success",
            **stats
        }

    except Exception as error:

        logger.exception(
            "Exchange rate ingestion failed"
        )

        finish_load_run(
            load_id=load_id,
            status="failed",
            source_version=source_version,
            error_message=str(error)
        )

        raise
