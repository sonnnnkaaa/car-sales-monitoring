from src.database.connection import database_session

from src.database.metadata import (
    utc_now,
    start_etl_run,
    finish_etl_run
)

from src.utils.config import load_config
from src.utils.logger import get_logger


logger = get_logger(__name__)


def execute_check(
    connection,
    run_id: int,
    table_name: str,
    check_name: str,
    check_type: str,
    query: str,
    severity: str = "failed",
    params: tuple = (),
    details: str | None = None
) -> dict:
    """Execute and save a data quality check."""

    row = connection.execute(
        query,
        params
    ).fetchone()

    total_rows = int(row["total_rows"])
    failed_rows = int(row["failed_rows"])

    status = (
        "passed"
        if failed_rows == 0
        else severity
    )

    connection.execute("""
        INSERT INTO quality_checks (
            run_id,
            table_name,
            check_name,
            check_type,
            checked_at,
            total_rows,
            failed_rows,
            status,
            details
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        run_id,
        table_name,
        check_name,
        check_type,
        utc_now(),
        total_rows,
        failed_rows,
        status,
        details
    ))

    message = (
        f"{table_name}.{check_name}: "
        f"{status.upper()} "
        f"({failed_rows}/{total_rows})"
    )

    if status == "passed":
        logger.info(message)

    elif status == "warning":
        logger.warning(message)

    else:
        logger.error(message)

    return {
        "table_name": table_name,
        "check_name": check_name,
        "check_type": check_type,
        "total_rows": total_rows,
        "failed_rows": failed_rows,
        "status": status
    }


def check_table_not_empty(
    connection,
    run_id: int,
    table_name: str
) -> dict:
    """Check that a table contains records."""

    query = f"""
        SELECT
            1 AS total_rows,
            CASE
                WHEN COUNT(*) = 0 THEN 1
                ELSE 0
            END AS failed_rows
        FROM {table_name}
    """

    return execute_check(
        connection,
        run_id,
        table_name=table_name,
        check_name="table_not_empty",
        check_type="completeness",
        query=query,
        severity="failed",
        details="Table must contain at least one record"
    )


def check_cars(
    connection,
    run_id: int,
    config: dict
) -> list:
    """Execute car data quality checks."""

    results = []

    rules = config["quality"]["cars"]

    # 1. Bronze must not be empty
    results.append(
        check_table_not_empty(
            connection,
            run_id,
            "bronze_cars"
        )
    )

    # 2. Silver must not be empty
    results.append(
        check_table_not_empty(
            connection,
            run_id,
            "silver_cars"
        )
    )

    # 3. Records missing after transformation
    results.append(execute_check(
        connection,
        run_id,
        table_name="silver_cars",
        check_name="missing_after_processing",
        check_type="completeness",
        query="""
            SELECT
                COUNT(*) AS total_rows,
                COUNT(*) - COUNT(s.id) AS failed_rows
            FROM bronze_cars b
            LEFT JOIN silver_cars s
                ON b.source_site = s.source_site
                AND b.id = s.id
        """,
        severity="warning",
        details="Bronze records missing from Silver"
    ))

    # 4. Duplicate listings
    results.append(execute_check(
        connection,
        run_id,
        table_name="silver_cars",
        check_name="duplicate_listings",
        check_type="uniqueness",
        query="""
            SELECT
                COALESCE(SUM(cnt), 0) AS total_rows,
                COALESCE(SUM(cnt - 1), 0) AS failed_rows
            FROM (
                SELECT COUNT(*) AS cnt
                FROM silver_cars
                GROUP BY source_site, id
            )
        """,
        severity="failed",
        details="Listing key must be unique"
    ))


    # 5-10. Car data validity checks
    validity_checks = [
        (
            "negative_duration",
            "validity",
            "days_on_market < 0 OR calculated_duration < 0",
            "Negative observation duration"
        ),
        (
            "zero_duration",
            "validity",
            "is_zero_duration = 1",
            "Zero observation duration"
        ),
        (
            "duration_mismatch",
            "consistency",
            f"duration_difference > {float(rules['duration_tolerance'])}",
            "Duration difference exceeds tolerance"
        ),
        (
            "price_anomalies",
            "validity",
            "is_price_anomaly = 1",
            "Price outside acceptable range"
        ),
        (
            "mileage_anomalies",
            "validity",
            "is_mileage_anomaly = 1",
            "Mileage outside acceptable range"
        ),
        (
            "missing_power",
            "completeness",
            "power_hp IS NULL",
            "Missing or invalid engine power"
        ),
        (
            "missing_mileage",
            "completeness",
            "mileage_km IS NULL",
            "Missing vehicle mileage"
        ),
        (
            "missing_vehicle_age",
            "completeness",
            "vehicle_age IS NULL",
            "Missing or invalid vehicle age"
        )
    ]

    for check_name, check_type, condition, details in validity_checks:

        query = f"""
            SELECT
                COUNT(*) AS total_rows,
                COUNT(
                    CASE WHEN {condition} THEN 1 END
                ) AS failed_rows
            FROM silver_cars
        """

        results.append(execute_check(
            connection,
            run_id,
            table_name="silver_cars",
            check_name=check_name,
            check_type=check_type,
            query=query,
            severity="warning",
            details=details
        ))

    # 11. Training sample availability
    results.append(execute_check(
        connection,
        run_id,
        table_name="silver_cars",
        check_name="training_sample_available",
        check_type="completeness",
        query="""
            SELECT
                1 AS total_rows,
                CASE
                    WHEN COUNT(*) = 0 THEN 1
                    ELSE 0
                END AS failed_rows
            FROM silver_cars
            WHERE is_valid_for_training = 1
        """,
        severity="failed",
        details="Training sample must not be empty"
    ))

    # 12. Training sample consistency
    zero_condition = ""

    if config["forecasting"]["exclude_zero_duration"]:
        zero_condition = "OR days_on_market = 0"

    results.append(execute_check(
        connection,
        run_id,
        table_name="silver_cars",
        check_name="training_sample_validity",
        check_type="consistency",
        query=f"""
            SELECT
                COUNT(*) AS total_rows,
                COUNT(
                    CASE WHEN
                        days_on_market < 0
                        OR calculated_duration < 0
                        OR duration_difference > ?
                        OR is_price_anomaly = 1
                        OR is_mileage_anomaly = 1
                        {zero_condition}
                    THEN 1 END
                ) AS failed_rows
            FROM silver_cars
            WHERE is_valid_for_training = 1
        """,
        params=(rules["duration_tolerance"],),
        severity="failed",
        details="Training records must satisfy quality rules"
    ))

    return results


def check_exchange_rates(
    connection,
    run_id: int,
    config: dict
) -> list:
    """Execute exchange rate quality checks."""

    results = []

    source_config = config["sources"]["exchange_rates"]

    rules = config["quality"]["exchange_rates"]

    currencies = source_config["currencies"]

    base_currency = source_config["base_currency"]

    placeholders = ", ".join(
        ["?"] * len(currencies)
    )

    # 1. Bronze must not be empty
    results.append(
        check_table_not_empty(
            connection,
            run_id,
            "bronze_exchange_rates"
        )
    )

    # 2. Silver must not be empty
    results.append(
        check_table_not_empty(
            connection,
            run_id,
            "silver_exchange_rates"
        )
    )

    # 3. Required currencies
    results.append(execute_check(
        connection,
        run_id,
        table_name="silver_exchange_rates",
        check_name="required_currencies",
        check_type="completeness",
        query=f"""
            SELECT
                ? AS total_rows,
                ? - COUNT(DISTINCT quote_currency)
                    AS failed_rows
            FROM silver_exchange_rates
            WHERE base_currency = ?
                AND quote_currency IN ({placeholders})
        """,
        params=(
            len(currencies),
            len(currencies),
            base_currency,
            *currencies
        ),
        severity="failed",
        details="All configured currencies must be available"
    ))

    # 4. Positive exchange rates
    results.append(execute_check(
        connection,
        run_id,
        table_name="silver_exchange_rates",
        check_name="positive_rates",
        check_type="validity",
        query="""
            SELECT
                COUNT(*) AS total_rows,
                COUNT(
                    CASE WHEN rate IS NULL OR rate <= ?
                    THEN 1 END
                ) AS failed_rows
            FROM silver_exchange_rates
        """,
        params=(rules["min_rate"],),
        severity="failed",
        details="Exchange rates must be positive"
    ))

    # 5. Continuous calendar
    results.append(execute_check(
        connection,
        run_id,
        table_name="silver_exchange_rates",
        check_name="calendar_continuity",
        check_type="completeness",
        query="""
            WITH calendar_stats AS (
                SELECT
                    base_currency,
                    quote_currency,
                    COUNT(*) AS actual_days,
                    CAST(
                        julianday(MAX(calendar_date))
                        - julianday(MIN(calendar_date))
                        + 1 AS INTEGER
                    ) AS expected_days
                FROM silver_exchange_rates
                GROUP BY base_currency, quote_currency
            )
            SELECT
                COUNT(*) AS total_rows,
                COUNT(
                    CASE WHEN actual_days <> expected_days
                    THEN 1 END
                ) AS failed_rows
            FROM calendar_stats
        """,
        severity="failed",
        details="Calendar must contain no missing dates"
    ))

    # 6. Forward Fill consistency
    results.append(execute_check(
        connection,
        run_id,
        table_name="silver_exchange_rates",
        check_name="forward_fill_consistency",
        check_type="consistency",
        query="""
            SELECT
                COUNT(*) AS total_rows,
                COUNT(
                    CASE WHEN
                        s.rate_date > s.calendar_date

                        OR s.staleness_days <> CAST(
                            julianday(s.calendar_date)
                            - julianday(s.rate_date)
                            AS INTEGER
                        )

                        OR s.is_forward_filled <> CASE
                            WHEN s.rate_date < s.calendar_date
                            THEN 1
                            ELSE 0
                        END

                        OR b.rate IS NULL

                        OR ABS(s.rate - b.rate) > 0.00000001

                        OR s.rate_date <> (
                            SELECT MAX(b2.rate_date)
                            FROM bronze_exchange_rates b2
                            WHERE b2.base_currency = s.base_currency
                                AND b2.quote_currency = s.quote_currency
                                AND b2.rate_date <= s.calendar_date
                                AND b2.rate > 0
                        )

                    THEN 1 END
                ) AS failed_rows

            FROM silver_exchange_rates s

            LEFT JOIN bronze_exchange_rates b
                ON s.rate_date = b.rate_date
                AND s.base_currency = b.base_currency
                AND s.quote_currency = b.quote_currency
        """,
        severity="failed",
        details="Forward Fill must use the latest past rate"
    ))

    # 7. Exchange rate freshness
    results.append(execute_check(
        connection,
        run_id,
        table_name="silver_exchange_rates",
        check_name="rate_staleness",
        check_type="freshness",
        query="""
            SELECT
                COUNT(*) AS total_rows,
                COUNT(
                    CASE WHEN staleness_days > ?
                    THEN 1 END
                ) AS failed_rows
            FROM silver_exchange_rates
        """,
        params=(rules["max_staleness_days"],),
        severity="warning",
        details="Exchange rate staleness exceeds threshold"
    ))

    # 8. Derived feature completeness
    results.append(execute_check(
        connection,
        run_id,
        table_name="silver_exchange_rates",
        check_name="derived_features_completeness",
        check_type="completeness",
        query="""
            WITH numbered_rates AS (
                SELECT
                    *,
                    ROW_NUMBER() OVER (
                        PARTITION BY
                            base_currency,
                            quote_currency
                        ORDER BY calendar_date
                    ) AS day_number
                FROM silver_exchange_rates
            )
            SELECT
                COUNT(*) AS total_rows,
                COUNT(
                    CASE WHEN
                        (day_number <= 7
                            AND change_7d IS NOT NULL)

                        OR (day_number > 7
                            AND change_7d IS NULL)

                        OR (day_number <= 30
                            AND change_30d IS NOT NULL)

                        OR (day_number > 30
                            AND change_30d IS NULL)

                        OR (day_number <= 30
                            AND volatility_30d IS NOT NULL)

                        OR (day_number > 30
                            AND volatility_30d IS NULL)

                        OR volatility_30d < 0

                    THEN 1 END
                ) AS failed_rows
            FROM numbered_rates
        """,
        severity="failed",
        details="Derived features must respect historical windows"
    ))

    return results


def check_cross_source(
    connection,
    run_id: int,
    config: dict
) -> list:
    """Execute cross-source quality checks."""

    results = []

    source_config = config["sources"]["exchange_rates"]

    currencies = source_config["currencies"]

    base_currency = source_config["base_currency"]

    max_staleness = (
        config["quality"]["exchange_rates"]
        ["max_staleness_days"]
    )

    placeholders = ", ".join(
        ["?"] * len(currencies)
    )

    # 1. Currency feature coverage
    results.append(execute_check(
        connection,
        run_id,
        table_name="silver_cars",
        check_name="exchange_rate_coverage",
        check_type="completeness",
        query=f"""
            WITH car_dates AS (
                SELECT DISTINCT observation_date
                FROM silver_cars
            ),
            coverage AS (
                SELECT
                    c.observation_date,
                    COUNT(DISTINCT e.quote_currency)
                        AS available_currencies

                FROM car_dates c

                LEFT JOIN silver_exchange_rates e
                    ON e.calendar_date = DATE(
                        c.observation_date, '-1 day'
                    )
                    AND e.base_currency = ?
                    AND e.quote_currency IN ({placeholders})
                    AND e.change_7d IS NOT NULL
                    AND e.change_30d IS NOT NULL
                    AND e.volatility_30d IS NOT NULL
                    AND e.staleness_days <= ?

                GROUP BY c.observation_date
            )
            SELECT
                COUNT(*) AS total_rows,
                COUNT(
                    CASE WHEN available_currencies <> ?
                    THEN 1 END
                ) AS failed_rows
            FROM coverage
        """,
        params=(
            base_currency,
            *currencies,
            max_staleness,
            len(currencies)
        ),
        severity="failed",
        details="Car dates must have complete past currency features"
    ))

    # 2. Foreign key integrity
    results.append(execute_check(
        connection,
        run_id,
        table_name="database",
        check_name="foreign_key_integrity",
        check_type="integrity",
        query="""
            SELECT
                1 AS total_rows,
                CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM pragma_foreign_key_check
                    )
                    THEN 1
                    ELSE 0
                END AS failed_rows
        """,
        severity="failed",
        details="Database must contain no foreign key violations"
    ))

    return results

def check_gold_exchange_rates(
    connection,
    run_id,
    config
):

    results = []

    source_config = config["sources"]["exchange_rates"]

    base_currency = source_config["base_currency"]
    currencies = source_config["currencies"]

    exchange_columns = []
    comparison_queries = []

    for currency in currencies:

        prefix = currency.lower()

        columns = {
            f"{base_currency.lower()}_{prefix}": "rate",
            f"{prefix}_change_7d": "change_7d",
            f"{prefix}_change_30d": "change_30d",
            f"{prefix}_volatility_30d": "volatility_30d"
        }

        exchange_columns.extend(columns.keys())

        conditions = " OR ".join(
            f"g.{gold_column} IS NOT s.{silver_column}"
            for gold_column, silver_column
            in columns.items()
        )

        comparison_queries.append(
            f"""
            SELECT
                COUNT(*) AS total_rows,
                COUNT(
                    CASE WHEN
                        s.calendar_date IS NULL
                        OR {conditions}
                    THEN 1 END
                ) AS failed_rows
            FROM gold_car_features g
            LEFT JOIN silver_exchange_rates s
                ON s.calendar_date =
                    DATE(g.observation_date, '-1 day')
                AND s.base_currency = ?
                AND s.quote_currency = ?
            """
        )

    missing_condition = " OR ".join(
        f"{column} IS NULL"
        for column in exchange_columns
    )

    completeness_query = f"""
        SELECT
            COUNT(*) AS total_rows,
            COUNT(
                CASE WHEN {missing_condition}
                THEN 1 END
            ) AS failed_rows
        FROM gold_car_features
    """

    results.append(
        execute_check(
            connection,
            run_id,
            table_name="gold_car_features",
            check_name="exchange_features_completeness",
            check_type="completeness",
            query=completeness_query,
            severity="failed",
            details="All exchange rate features must be present"
        )
    )

    union_query = " UNION ALL ".join(
        comparison_queries
    )

    consistency_query = f"""
        SELECT
            SUM(total_rows) AS total_rows,
            SUM(failed_rows) AS failed_rows
        FROM (
            {union_query}
        )
    """

    params = tuple(
        value
        for currency in currencies
        for value in (base_currency, currency)
    )

    results.append(
        execute_check(
            connection,
            run_id,
            table_name="gold_car_features",
            check_name="exchange_features_consistency",
            check_type="consistency",
            query=consistency_query,
            severity="failed",
            params=params,
            details="Exchange features must match previous calendar day"
        )
    )

    return results

def check_gold(connection, run_id, config):

    results = []

    for table_name in [
        "gold_car_features",
        "gold_market_daily"
    ]:

        results.append(
            check_table_not_empty(
                connection,
                run_id,
                table_name
            )
        )

    checks = [
        (
            "gold_car_features",
            "feature_row_consistency",
            "consistency",
            """
            SELECT
                (
                    SELECT COUNT(*)
                    FROM silver_cars
                ) + (
                    SELECT COUNT(*)
                    FROM gold_car_features
                ) AS total_rows,

                (
                    SELECT COUNT(*)
                    FROM silver_cars s
                    LEFT JOIN gold_car_features g
                        ON s.source_site = g.source_site
                        AND s.id = g.id
                    WHERE g.id IS NULL
                ) + (
                    SELECT COUNT(*)
                    FROM gold_car_features g
                    LEFT JOIN silver_cars s
                        ON g.source_site = s.source_site
                        AND g.id = s.id
                    WHERE s.id IS NULL
                ) AS failed_rows
            """,
            "Silver and Gold listing keys must match"
        ),
        (
            "gold_car_features",
            "training_flag_consistency",
            "consistency",
            """
            SELECT
                COUNT(*) AS total_rows,
                COUNT(
                    CASE WHEN
                        g.is_valid_for_training
                            IS NOT s.is_valid_for_training
                        OR g.days_on_market
                            IS NOT s.days_on_market
                        OR g.observation_date
                            IS NOT s.observation_date
                    THEN 1 END
                ) AS failed_rows
            FROM gold_car_features g
            JOIN silver_cars s
                ON g.source_site = s.source_site
                AND g.id = s.id
            """,
            "Training flags, dates and target must match Silver"
        ),
        (
            "gold_market_daily",
            "aggregate_count_consistency",
            "consistency",
            """
            WITH silver AS (
                SELECT
                    COUNT(*) AS total_listings,
                    SUM(is_valid_for_training)
                        AS valid_listings,
                    SUM(is_zero_duration)
                        AS zero_duration
                FROM silver_cars
            ),
            gold AS (
                SELECT
                    SUM(listing_count)
                        AS total_listings,
                    SUM(valid_listing_count)
                        AS valid_listings,
                    SUM(zero_duration_count)
                        AS zero_duration
                FROM gold_market_daily
            )
            SELECT
                3 AS total_rows,
                (
                    silver.total_listings
                        IS NOT gold.total_listings
                ) + (
                    silver.valid_listings
                        IS NOT gold.valid_listings
                ) + (
                    silver.zero_duration
                        IS NOT gold.zero_duration
                ) AS failed_rows
            FROM silver, gold
            """,
            "Aggregate counts must match Silver"
        ),
        (
            "gold_market_daily",
            "aggregate_validity",
            "validity",
            """
            SELECT
                COUNT(*) AS total_rows,
                COUNT(
                    CASE WHEN
                        listing_count <= 0
                        OR valid_listing_count > listing_count
                        OR valid_listing_count < 0
                        OR zero_duration_count > listing_count
                        OR zero_duration_count < 0
                        OR avg_price < 0
                        OR median_price < 0
                        OR avg_days_on_market < 0
                        OR median_days_on_market < 0
                        OR (
                            valid_listing_count = 0
                            AND (
                                avg_days_on_market IS NOT NULL
                                OR median_days_on_market IS NOT NULL
                            )
                        )
                        OR (
                            valid_listing_count > 0
                            AND (
                                avg_days_on_market IS NULL
                                OR median_days_on_market IS NULL
                            )
                        )
                    THEN 1 END
                ) AS failed_rows
            FROM gold_market_daily
            """,
            "Market aggregates must be logically consistent"
        )
    ]

    for (
        table_name,
        check_name,
        check_type,
        query,
        details
    ) in checks:

        results.append(
            execute_check(
                connection,
                run_id,
                table_name=table_name,
                check_name=check_name,
                check_type=check_type,
                query=query,
                severity="failed",
                details=details
            )
        )

    results.extend(
        check_gold_exchange_rates(
            connection,
            run_id,
            config
        )
    )

    return results


def run_quality_checks(
    run_id,
    include_gold=False
):

    config = load_config()

    results = []

    with database_session() as connection:

        results.extend(
            check_cars(
                connection,
                run_id,
                config
            )
        )

        results.extend(
            check_exchange_rates(
                connection,
                run_id,
                config
            )
        )

        results.extend(
            check_cross_source(
                connection,
                run_id,
                config
            )
        )

        if include_gold:

            results.extend(
                check_gold(
                    connection,
                    run_id,
                    config
                )
            )

    stats = {
        "total_checks": len(results),

        "passed": sum(
            result["status"] == "passed"
            for result in results
        ),

        "warning": sum(
            result["status"] == "warning"
            for result in results
        ),

        "failed": sum(
            result["status"] == "failed"
            for result in results
        )
    }

    logger.info(
        "Data quality checks completed: %s",
        stats
    )

    return stats

def run_gold_quality_checks(run_id):

    config = load_config()

    with database_session() as connection:

        results = check_gold(
            connection,
            run_id,
            config
        )

    stats = {
        "total_checks": len(results),

        "passed": sum(
            result["status"] == "passed"
            for result in results
        ),

        "warning": sum(
            result["status"] == "warning"
            for result in results
        ),

        "failed": sum(
            result["status"] == "failed"
            for result in results
        )
    }

    logger.info(
        "Gold quality checks completed: %s",
        stats
    )

    return stats

if __name__ == "__main__":

    from src.utils.logger import setup_logging
    from src.database.init_db import init_database

    setup_logging()

    init_database()

    run_id = start_etl_run()

    try:

        stats = run_quality_checks(
            run_id,
            include_gold=True
        )

        if stats["failed"] > 0:

            finish_etl_run(
                run_id,
                status="failed",
                error_message="Critical data quality violations"
            )

        else:

            finish_etl_run(
                run_id,
                status="success"
            )

    except Exception as error:

        finish_etl_run(
            run_id,
            status="failed",
            error_message=str(error)
        )

        logger.exception(
            "Data quality checks failed"
        )

        raise

    raise SystemExit(
        1 if stats["failed"] > 0 else 0
    )
