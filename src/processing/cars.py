import pandas as pd
import numpy as np
from src.database.connection import database_session
from src.database.metadata import utc_now
from src.processing.dictionaries import (
    load_category_mapping
)
from src.utils.config import load_config
from src.utils.logger import get_logger


logger = get_logger(__name__)


SILVER_COLUMNS = [
    "id",
    "source_site",
    "seller_country",
    "make",
    "model",
    "price_eur",
    "mileage_km",
    "reg_year",
    "vehicle_age",
    "power_hp",
    "fuel",
    "transmission",
    "body_type",
    "color",
    "accident_free",
    "first_seen_at",
    "delisted_at",
    "observation_date",
    "days_on_market",
    "calculated_duration",
    "duration_difference",
    "is_zero_duration",
    "is_price_anomaly",
    "is_mileage_anomaly",
    "is_valid_for_training",
    "processed_at"
]


def read_bronze_cars() -> pd.DataFrame:
    """Read car records from Bronze."""

    with database_session() as connection:

        df = pd.read_sql_query("""
            SELECT
                id,
                source_site,
                seller_country,
                make,
                model,
                price_eur,
                mileage_km,
                reg_year,
                power_hp,
                fuel,
                transmission,
                body_type,
                color,
                accident_free,
                first_seen_at,
                delisted_at,
                days_on_market
            FROM bronze_cars
        """, connection)

    logger.info(
        "Read %d car records from Bronze",
        len(df)
    )

    return df


def repair_encoding(value: str) -> str:
    """Try to repair common encoding errors."""

    if not isinstance(value, str):
        return value

    if any(marker in value for marker in ["Ã", "Â", "â"]):

        for encoding in ["cp1252", "latin1"]:

            try:
                return value.encode(
                    encoding
                ).decode("utf-8")

            except UnicodeError:
                continue

    return value


def clean_text(
    series: pd.Series,
    missing_category: str
) -> pd.Series:
    """Clean text values."""

    series = (
        series.astype("string")
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
    )

    series = series.map(
        repair_encoding,
        na_action="ignore"
    )

    series = series.replace("", pd.NA)

    return series.fillna(missing_category)


def repair_encoding(value: str) -> str:
    """Repair common encoding errors."""

    if not isinstance(value, str):
        return value

    for _ in range(3):

        if not any(
            marker in value
            for marker in ["Ã", "Â", "â"]
        ):
            break

        repaired = False

        for encoding in ["cp1252", "latin1"]:

            try:
                new_value = value.encode(
                    encoding
                ).decode("utf-8")

                if new_value != value:
                    value = new_value
                    repaired = True
                    break

            except UnicodeError:
                continue

        if not repaired:
            break

    return value


def clean_text(
    series: pd.Series,
    missing_category: str
) -> pd.Series:
    """Clean text values."""

    series = (
        series.astype("string")
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
    )

    series = series.map(
        repair_encoding,
        na_action="ignore"
    )

    series = series.replace("", pd.NA)

    return series.fillna(missing_category)


def normalize_category(
    series: pd.Series,
    field_name: str,
    missing_category: str
) -> pd.Series:
    """Normalize categories using database mappings."""

    mapping = load_category_mapping(field_name)

    cleaned = clean_text(
        series,
        missing_category
    )

    keys = cleaned.str.casefold()

    if field_name == "color":

        keys = (
            keys.str.replace(
                r"\b(metallic|matt)\b",
                "",
                regex=True
            )
            .str.replace(r"\s+", " ", regex=True)
            .str.strip()
            .replace("", missing_category)
        )

    normalized = keys.map(mapping)

    unmapped = (
        normalized.isna()
        & keys.ne(missing_category)
    )

    logger.info(
        "%s: %d records without dictionary mapping",
        field_name,
        unmapped.sum()
    )

    return normalized.fillna(keys)


def process_dates(df: pd.DataFrame) -> pd.DataFrame:
    """Process dates and calculate observation duration."""

    df["first_seen_at"] = pd.to_datetime(
        df["first_seen_at"],
        format="mixed",
        errors="coerce",
        utc=True
    )

    df["delisted_at"] = pd.to_datetime(
        df["delisted_at"],
        format="mixed",
        errors="coerce",
        utc=True
    )

    df["days_on_market"] = pd.to_numeric(
        df["days_on_market"],
        errors="coerce"
    )

    invalid_dates = (
        df["first_seen_at"].isna()
        | df["delisted_at"].isna()
        | df["days_on_market"].isna()
        | ~np.isfinite(df["days_on_market"])
    )

    if invalid_dates.any():

        logger.warning(
            "Excluded from Silver: %d records "
            "with invalid dates or duration",
            invalid_dates.sum()
        )

        df = df.loc[~invalid_dates].copy()

    df["observation_date"] = (
        df["first_seen_at"].dt.strftime("%Y-%m-%d")
    )

    df["calculated_duration"] = (
        df["delisted_at"] - df["first_seen_at"]
    ).dt.total_seconds() / 86400

    df["duration_difference"] = (
        df["calculated_duration"]
        - df["days_on_market"]
    ).abs()

    df["is_zero_duration"] = (
        df["days_on_market"] == 0
    ).astype(int)

    return df


def process_numeric(
    df: pd.DataFrame,
    config: dict
) -> pd.DataFrame:
    """Process numerical car features."""

    rules = config["quality"]["cars"]

    numeric_columns = [
        "price_eur",
        "mileage_km",
        "reg_year",
        "power_hp",
        "accident_free"
    ]

    for column in numeric_columns:

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        ).replace(
            [np.inf, -np.inf],
            np.nan
        )

    # Price anomalies
    df["is_price_anomaly"] = (
        df["price_eur"].isna()
        | (df["price_eur"] <= rules["min_price"])
        | (df["price_eur"] > rules["max_price"])
    ).astype(int)

    # Mileage anomalies
    df["is_mileage_anomaly"] = (
        df["mileage_km"].isna()
        | (df["mileage_km"] < rules["min_mileage"])
        | (df["mileage_km"] > rules["max_mileage"])
    ).astype(int)

    # Invalid power values
    invalid_power = (
        (df["power_hp"] <= rules["min_power"])
        | (df["power_hp"] > rules["max_power"])
    )

    df.loc[invalid_power, "power_hp"] = np.nan

    # Registration year
    observation_year = (
        df["first_seen_at"].dt.year
    )

    invalid_year = (
        (df["reg_year"] < rules["min_reg_year"])
        | (df["reg_year"] > observation_year)
    )

    df.loc[invalid_year, "reg_year"] = np.nan

    # Vehicle age
    df["vehicle_age"] = (
        observation_year - df["reg_year"]
    )

    # Accident status
    df["accident_free"] = (
        df["accident_free"]
        .where(df["accident_free"].isin([0, 1]))
    )

    return df


def mark_training_records(
    df: pd.DataFrame,
    config: dict
) -> pd.DataFrame:
    """Mark records suitable for model training."""

    rules = config["quality"]["cars"]

    valid = (
        (df["days_on_market"] >= 0)
        & (df["calculated_duration"] >= 0)
        & (
            df["duration_difference"]
            <= rules["duration_tolerance"]
        )
        & (df["is_price_anomaly"] == 0)
        & (df["is_mileage_anomaly"] == 0)
        & df["vehicle_age"].notna()
    )

    if config["forecasting"]["exclude_zero_duration"]:

        valid = (
            valid
            & (df["days_on_market"] > 0)
        )

    df["is_valid_for_training"] = valid.astype(int)

    return df


def transform_cars(
    df: pd.DataFrame,
    config: dict
) -> pd.DataFrame:
    """Transform Bronze car records into Silver."""

    df = df.copy()

    missing_category = (
        config["processing"]["missing_category"]
    )

    # Text cleaning
    for column in ["seller_country", "make", "model"]:

        df[column] = clean_text(
            df[column],
            missing_category
        )

    df["seller_country"] = (
        df["seller_country"].str.upper()
    )

    # Category normalization
    for column in [
        "fuel",
        "transmission",
        "body_type",
        "color"
    ]:

        df[column] = normalize_category(
            df[column],
            column,
            missing_category
        )

    # Date processing
    df = process_dates(df)

    # Numeric processing
    df = process_numeric(df, config)

    # Training eligibility
    df = mark_training_records(df, config)

    # Convert dates for SQLite
    for column in [
        "first_seen_at",
        "delisted_at"
    ]:

        df[column] = df[column].dt.strftime(
            "%Y-%m-%dT%H:%M:%S.%f+00:00"
        )

    # Integer features
    for column in [
        "mileage_km",
        "reg_year",
        "vehicle_age",
        "accident_free"
    ]:

        df[column] = df[column].astype("Int64")

    df["processed_at"] = utc_now()

    return df[SILVER_COLUMNS]


def save_silver_cars(
    df: pd.DataFrame,
    batch_size: int = 10000
) -> None:
    """Save processed car records to Silver."""

    columns = SILVER_COLUMNS

    placeholders = ", ".join(
        ["?"] * len(columns)
    )

    update_columns = [
        column
        for column in columns
        if column not in ["source_site", "id"]
    ]

    update_clause = ", ".join(
        f"{column} = excluded.{column}"
        for column in update_columns
    )

    query = f"""
        INSERT INTO silver_cars (
            {", ".join(columns)}
        )
        VALUES ({placeholders})

        ON CONFLICT (source_site, id)
        DO UPDATE SET
            {update_clause}
    """

    with database_session() as connection:

        for start in range(0, len(df), batch_size):

            batch = df.iloc[
                start:start + batch_size
            ]

            # Convert pandas missing values to None
            batch = batch.astype(object).where(
                pd.notna(batch),
                None
            )

            records = batch.itertuples(
                index=False,
                name=None
            )

            connection.executemany(
                query,
                records
            )

            logger.debug(
                "Saved %d Silver records",
                len(batch)
            )

    logger.info(
        "Saved %d records to silver_cars",
        len(df)
    )


def process_cars() -> dict:
    """Execute Silver car processing."""

    logger.info(
        "Starting Silver car processing"
    )

    config = load_config()

    df = read_bronze_cars()

    rows_received = len(df)

    if df.empty:
        raise ValueError(
            "bronze_cars contains no records"
        )

    df = transform_cars(df, config)

    if df.empty:
        raise ValueError(
            "No car records remaining after transformation"
        )

    save_silver_cars(
        df,
        batch_size=config["sources"]["cars"]["batch_size"]
    )

    stats = {
        "rows_received": rows_received,
        "rows_processed": len(df),
        "rows_excluded": rows_received - len(df),
        "zero_duration": int(
            df["is_zero_duration"].sum()
        ),
        "price_anomalies": int(
            df["is_price_anomaly"].sum()
        ),
        "mileage_anomalies": int(
            df["is_mileage_anomaly"].sum()
        ),
        "valid_for_training": int(
            df["is_valid_for_training"].sum()
        )
    }

    logger.info(
        "Silver car processing completed: %s",
        stats
    )

    return stats

# if __name__ == "__main__":

#     from src.utils.logger import setup_logging
#     from src.database.init_db import init_database
#     from src.processing.dictionaries import init_dictionaries

#     setup_logging()

#     init_database()

#     init_dictionaries()

#     process_cars()