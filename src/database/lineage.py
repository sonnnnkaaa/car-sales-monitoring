from src.database.connection import database_session
from src.utils.config import load_config
from src.utils.logger import get_logger

from src.ingestion.cars import (
    CAR_COLUMNS,
    COLUMN_ALIASES,
    OPTIONAL_COLUMNS
)


logger = get_logger(__name__)

def get_bronze_lineage():

    records = []

    for column in CAR_COLUMNS:

        description = "Direct loading from Parquet"

        if column in OPTIONAL_COLUMNS:
            description += "; NULL if field is absent"

        records.append((
            "huggingface_cars",
            column,
            "bronze_cars",
            column,
            "direct",
            description
        ))

    for source, target in COLUMN_ALIASES.items():

        records.append((
            "huggingface_cars",
            source,
            "bronze_cars",
            target,
            "rename",
            "Source schema adaptation"
        ))

    rate_fields = [
        ("rates.date", "rate_date"),
        ("base", "base_currency"),
        ("rates.currency", "quote_currency"),
        ("rates.value", "rate")
    ]

    for source, target in rate_fields:

        records.append((
            "frankfurter_api",
            source,
            "bronze_exchange_rates",
            target,
            "json_extract",
            "Extraction from API response"
        ))

    return records

def get_silver_lineage():

    records = []

    car_rules = [
        ("id", "id", "direct"),
        ("source_site", "source_site", "direct"),
        ("seller_country", "seller_country", "normalize"),
        ("make", "make", "clean_text"),
        ("model", "model", "clean_text"),
        ("price_eur", "price_eur", "numeric_conversion"),
        ("mileage_km", "mileage_km", "numeric_conversion"),
        ("reg_year", "reg_year", "validate"),
        ("power_hp", "power_hp", "validate"),
        ("fuel", "fuel", "dictionary_mapping"),
        ("transmission", "transmission", "dictionary_mapping"),
        ("body_type", "body_type", "dictionary_mapping"),
        ("color", "color", "dictionary_mapping"),
        ("accident_free", "accident_free", "validate"),
        ("first_seen_at", "first_seen_at", "datetime_parse"),
        ("delisted_at", "delisted_at", "datetime_parse"),
        ("first_seen_at", "observation_date", "extract_date"),
        ("days_on_market", "days_on_market", "numeric_conversion"),

        (
            "first_seen_at, reg_year",
            "vehicle_age",
            "calculation"
        ),
        (
            "first_seen_at, delisted_at",
            "calculated_duration",
            "calculation"
        ),
        (
            "first_seen_at, delisted_at, days_on_market",
            "duration_difference",
            "calculation"
        ),
        (
            "days_on_market",
            "is_zero_duration",
            "quality_rule"
        ),
        (
            "price_eur",
            "is_price_anomaly",
            "quality_rule"
        ),
        (
            "mileage_km",
            "is_mileage_anomaly",
            "quality_rule"
        ),
        (
            "days_on_market, first_seen_at, delisted_at, "
            "price_eur, mileage_km",
            "is_valid_for_training",
            "quality_rule"
        )
    ]

    for source, target, transformation in car_rules:

        records.append((
            "bronze_cars",
            source,
            "silver_cars",
            target,
            transformation,
            f"{transformation}: {source} -> {target}"
        ))

    rate_rules = [
        (
            "rate_date",
            "calendar_date",
            "calendar_expansion",
            "Creation of continuous daily calendar"
        ),
        (
            "rate_date",
            "rate_date",
            "forward_fill",
            "Date of last available exchange rate"
        ),
        (
            "base_currency",
            "base_currency",
            "direct",
            "Base currency"
        ),
        (
            "quote_currency",
            "quote_currency",
            "direct",
            "Quote currency"
        ),
        (
            "rate",
            "rate",
            "forward_fill",
            "Last available exchange rate"
        ),
        (
            "rate",
            "change_7d",
            "calculation",
            "Relative exchange rate change over 7 days"
        ),
        (
            "rate",
            "change_30d",
            "calculation",
            "Relative exchange rate change over 30 days"
        ),
        (
            "rate",
            "volatility_30d",
            "rolling_std",
            "Standard deviation of daily returns over 30 days"
        ),
        (
            "rate_date",
            "staleness_days",
            "calculation",
            "Calendar date minus original rate date"
        ),
        (
            "rate_date",
            "is_forward_filled",
            "quality_flag",
            "Rate carried forward from an earlier date"
        )
    ]

    for source, target, transformation, description in rate_rules:

        records.append((
            "bronze_exchange_rates",
            source,
            "silver_exchange_rates",
            target,
            transformation,
            description
        ))

    return records

def get_gold_lineage(config):

    records = []

    car_fields = [
        "id",
        "source_site",
        "observation_date",
        "seller_country",
        "make",
        "model",
        "price_eur",
        "mileage_km",
        "vehicle_age",
        "power_hp",
        "fuel",
        "transmission",
        "body_type",
        "color",
        "accident_free",
        "days_on_market",
        "is_valid_for_training"
    ]

    for column in car_fields:

        records.append((
            "silver_cars",
            column,
            "gold_car_features",
            column,
            "direct",
            "Transfer of prepared car attributes"
        ))

    source_config = config["sources"]["exchange_rates"]

    base = source_config["base_currency"].lower()

    for currency in source_config["currencies"]:

        prefix = currency.lower()

        rate_fields = {
            "rate": f"{base}_{prefix}",
            "change_7d": f"{prefix}_change_7d",
            "change_30d": f"{prefix}_change_30d",
            "volatility_30d": f"{prefix}_volatility_30d"
        }

        for source, target in rate_fields.items():

            records.append((
                "silver_exchange_rates",
                source,
                "gold_car_features",
                target,
                "pivot_and_join",
                f"Currency {currency}; "
                "join using previous calendar day"
            ))

    aggregate_rules = [
        (
            "observation_date",
            "observation_date",
            "group_by",
            "Grouping by first observation date"
        ),
        (
            "seller_country",
            "seller_country",
            "group_by",
            "Grouping by seller country"
        ),
        (
            "make",
            "make",
            "group_by",
            "Grouping by car make"
        ),
        (
            "id",
            "listing_count",
            "count",
            "Number of listings in group"
        ),
        (
            "is_valid_for_training",
            "valid_listing_count",
            "sum",
            "Number of valid training records"
        ),
        (
            "price_eur, is_price_anomaly",
            "avg_price",
            "mean",
            "Mean price excluding price anomalies"
        ),
        (
            "price_eur, is_price_anomaly",
            "median_price",
            "median",
            "Median price excluding price anomalies"
        ),
        (
            "days_on_market, is_valid_for_training",
            "avg_days_on_market",
            "mean",
            "Mean duration of valid training records"
        ),
        (
            "days_on_market, is_valid_for_training",
            "median_days_on_market",
            "median",
            "Median duration of valid training records"
        ),
        (
            "is_zero_duration",
            "zero_duration_count",
            "sum",
            "Number of zero-duration records"
        )
    ]

    for source, target, transformation, description in aggregate_rules:

        records.append((
            "silver_cars",
            source,
            "gold_market_daily",
            target,
            transformation,
            description
        ))

    return records

def save_lineage(records):

    query = """
        INSERT INTO data_lineage (
            source_name,
            source_field,
            target_table,
            target_field,
            transformation,
            description
        )
        VALUES (?, ?, ?, ?, ?, ?)

        ON CONFLICT (
            source_name,
            source_field,
            target_table,
            target_field
        )
        DO UPDATE SET
            transformation = excluded.transformation,
            description = excluded.description

        WHERE
            data_lineage.transformation
                IS NOT excluded.transformation
            OR data_lineage.description
                IS NOT excluded.description
    """

    with database_session() as connection:

        before = connection.total_changes

        connection.executemany(
            query,
            records
        )

        changed = connection.total_changes - before

    return changed

def register_data_lineage():

    logger.info("Starting data lineage registration")

    config = load_config()

    records = []

    records.extend(get_bronze_lineage())
    records.extend(get_silver_lineage())
    records.extend(get_gold_lineage(config))

    changed = save_lineage(records)

    stats = {
        "lineage_records": len(records),
        "rows_changed": changed,
        "rows_unchanged": len(records) - changed
    }

    logger.info(
        "Data lineage registration completed: %s",
        stats
    )

    return stats

def register_forecasting_lineage():

    rules = [
        (
            "gold_car_features",
            "is_valid_for_training",
            "gold_model_runs",
            "train_rows",
            "filter_and_temporal_split",
            "Количество записей обучающей выборки"
        ),
        (
            "gold_car_features",
            "is_valid_for_training",
            "gold_model_runs",
            "test_rows",
            "filter_and_temporal_split",
            "Количество записей тестовой выборки"
        ),
        (
            "gold_car_features",
            "observation_date",
            "gold_model_runs",
            "train_start",
            "min",
            "Начало обучающего периода"
        ),
        (
            "gold_car_features",
            "observation_date",
            "gold_model_runs",
            "train_end",
            "max",
            "Конец обучающего периода"
        ),
        (
            "gold_car_features",
            "observation_date",
            "gold_model_runs",
            "test_start",
            "min",
            "Начало тестового периода"
        ),
        (
            "gold_car_features",
            "observation_date",
            "gold_model_runs",
            "test_end",
            "max",
            "Конец тестового периода"
        ),
        (
            "silver_cars",
            "delisted_at",
            "gold_model_runs",
            "train_rows",
            "temporal_filter",
            "Исключение незавершённых к границе обучения наблюдений"
        ),
        (
            "config/config.yaml",
            "forecasting",
            "gold_model_runs",
            "parameters",
            "model_configuration",
            "Параметры обучения модели"
        ),
        (
            "src/forecasting/dataset.py",
            "get_feature_columns",
            "gold_model_runs",
            "feature_set",
            "feature_selection",
            "Список использованных признаков"
        ),
        (
            "gold_car_features",
            "source_site",
            "gold_predictions",
            "source_site",
            "direct",
            "Источник объявления"
        ),
        (
            "gold_car_features",
            "id",
            "gold_predictions",
            "car_id",
            "direct",
            "Идентификатор объявления"
        ),
        (
            "gold_car_features",
            "days_on_market",
            "gold_predictions",
            "actual_days",
            "direct",
            "Фактический срок наблюдения"
        ),
        (
            "gold_car_features",
            "days_on_market",
            "gold_predictions",
            "predicted_days",
            "baseline_median",
            "Медиана целевой переменной обучающей выборки"
        ),
        (
            "gold_car_features",
            "selected_features",
            "gold_predictions",
            "predicted_days",
            "catboost_regression",
            "Прогноз обученной модели CatBoost"
        ),
        (
            "gold_predictions",
            "actual_days, predicted_days",
            "gold_model_metrics",
            "metric_value",
            "model_evaluation",
            "Расчёт MAE, RMSE, MedAE и R2"
        )
    ]

    with database_session() as connection:

        connection.executemany(
            """
            INSERT INTO data_lineage (
                source_name,
                source_field,
                target_table,
                target_field,
                transformation,
                description
            )
            VALUES (?, ?, ?, ?, ?, ?)

            ON CONFLICT (
                source_name,
                source_field,
                target_table,
                target_field
            )
            DO UPDATE SET
                transformation = excluded.transformation,
                description = excluded.description
            """,
            rules
        )

    logger.info(
        "Forecasting lineage registered: %d rules",
        len(rules)
    )

    return len(rules)