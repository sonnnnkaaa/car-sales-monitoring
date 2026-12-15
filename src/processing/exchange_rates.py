
import pandas as pd
import numpy as np

from datetime import datetime, timezone

from src.database.connection import database_session
from src.database.metadata import utc_now

from src.utils.config import load_config
from src.utils.logger import get_logger


logger = get_logger(__name__)


SILVER_COLUMNS = [
    "calendar_date",
    "rate_date",
    "base_currency",
    "quote_currency",
    "rate",
    "change_7d",
    "change_30d",
    "volatility_30d",
    "staleness_days",
    "is_forward_filled",
    "processed_at"
]


def read_bronze_exchange_rates() -> pd.DataFrame:
    """Read exchange rates from Bronze."""

    with database_session() as connection:

        df = pd.read_sql_query("""
            SELECT
                rate_date,
                base_currency,
                quote_currency,
                rate
            FROM bronze_exchange_rates
            ORDER BY
                base_currency,
                quote_currency,
                rate_date
        """, connection)

    logger.info(
        "Read %d exchange rate records from Bronze",
        len(df)
    )

    return df


def clean_exchange_rates(
    df: pd.DataFrame,
    config: dict
) -> pd.DataFrame:
    """Clean raw exchange rate records."""

    df = df.copy()

    df["rate_date"] = pd.to_datetime(
        df["rate_date"],
        format="%Y-%m-%d",
        errors="coerce"
    )

    df["rate"] = pd.to_numeric(
        df["rate"],
        errors="coerce"
    )

    min_rate = (
        config["quality"]["exchange_rates"]["min_rate"]
    )

    invalid = (
        df["rate_date"].isna()
        | df["rate"].isna()
        | ~np.isfinite(df["rate"])
        | (df["rate"] <= min_rate)
    )

    if invalid.any():

        logger.warning(
            "Excluded %d invalid exchange rate records",
            invalid.sum()
        )

    df = df.loc[~invalid].copy()

    return df


def create_calendar(
    df: pd.DataFrame,
    end_date: pd.Timestamp
) -> pd.DataFrame:
    """Create a continuous daily exchange rate series."""

    base_currency = df["base_currency"].iloc[0]

    quote_currency = df["quote_currency"].iloc[0]

    df = df.sort_values("rate_date").copy()

    calendar = pd.date_range(
        start=df["rate_date"].min(),
        end=end_date,
        freq="D"
    )

    df = df.set_index("rate_date", drop=False)

    df = df.reindex(calendar)

    # Mark dates without published rates
    df["is_forward_filled"] = (
        df["rate"].isna().astype(int)
    )

    # Fill missing rates using past observations
    df["rate"] = df["rate"].ffill()

    df["rate_date"] = df["rate_date"].ffill()

    # Restore currency identifiers
    df["base_currency"] = base_currency

    df["quote_currency"] = quote_currency

    df.index.name = "calendar_date"

    df = df.reset_index()

    # Calculate rate staleness
    df["staleness_days"] = (
        df["calendar_date"] - df["rate_date"]
    ).dt.days

    return df


def calculate_features(
    df: pd.DataFrame,
    config: dict
) -> pd.DataFrame:
    """Calculate exchange rate features."""

    df = df.sort_values(
        "calendar_date"
    ).copy()

    windows = config["processing"]["exchange_rate_windows"]

    for window in windows:

        df[f"change_{window}d"] = (
            df["rate"].pct_change(
                periods=window,
                fill_method=None
            )
        )

    daily_returns = df["rate"].pct_change(
        fill_method=None
    )

    df["volatility_30d"] = (
        daily_returns
        .rolling(
            window=30,
            min_periods=30
        )
        .std()
    )

    return df


def transform_exchange_rates(
    df: pd.DataFrame,
    config: dict
) -> pd.DataFrame:
    """Transform Bronze exchange rates into Silver."""

    df = clean_exchange_rates(df, config)

    if df.empty:
        raise ValueError(
            "No valid exchange rate records"
        )

    source_config = config["sources"]["exchange_rates"]

    df = df.loc[
        (df["base_currency"] == source_config["base_currency"])
        & df["quote_currency"].isin(
            source_config["currencies"]
        )
    ].copy()

    missing_currencies = (
        set(source_config["currencies"])
        - set(df["quote_currency"])
    )

    if missing_currencies:
        raise ValueError(
            f"Missing currencies: {missing_currencies}"
        )

    end_date = pd.Timestamp(
        datetime.now(timezone.utc).date()
    )

    processed_groups = []

    for (base, quote), group in df.groupby(
        ["base_currency", "quote_currency"]
    ):

        logger.info(
            "Processing currency pair %s/%s",
            base,
            quote
        )

        group = create_calendar(
            group,
            end_date
        )

        group = calculate_features(
            group,
            config
        )

        processed_groups.append(group)

    result = pd.concat(
        processed_groups,
        ignore_index=True
    )

    # Convert dates for SQLite
    for column in ["calendar_date", "rate_date"]:

        result[column] = (
            result[column].dt.strftime("%Y-%m-%d")
        )

    result["processed_at"] = utc_now()

    return result[SILVER_COLUMNS]


def save_silver_exchange_rates(
    df: pd.DataFrame
) -> None:
    """Save processed exchange rates to Silver."""

    columns = SILVER_COLUMNS

    placeholders = ", ".join(
        ["?"] * len(columns)
    )

    key_columns = [
        "calendar_date",
        "base_currency",
        "quote_currency"
    ]

    update_columns = [
        column
        for column in columns
        if column not in key_columns
    ]

    update_clause = ", ".join(
        f"{column} = excluded.{column}"
        for column in update_columns
    )

    query = f"""
        INSERT INTO silver_exchange_rates (
            {", ".join(columns)}
        )
        VALUES ({placeholders})

        ON CONFLICT (
            calendar_date,
            base_currency,
            quote_currency
        )
        DO UPDATE SET
            {update_clause}
    """

    records = (
        df.astype(object)
        .where(pd.notna(df), None)
        .itertuples(index=False, name=None)
    )

    with database_session() as connection:

        connection.executemany(
            query,
            records
        )

    logger.info(
        "Saved %d records to silver_exchange_rates",
        len(df)
    )


def process_exchange_rates() -> dict:
    """Execute Silver exchange rate processing."""

    logger.info(
        "Starting Silver exchange rate processing"
    )

    config = load_config()

    df = read_bronze_exchange_rates()

    if df.empty:
        raise ValueError(
            "bronze_exchange_rates contains no records"
        )

    rows_received = len(df)

    df = transform_exchange_rates(
        df,
        config
    )

    save_silver_exchange_rates(df)

    max_staleness = (
        config["quality"]["exchange_rates"]
        ["max_staleness_days"]
    )

    stats = {
        "rows_received": rows_received,

        "rows_processed": len(df),

        "currencies": int(
            df["quote_currency"].nunique()
        ),

        "calendar_days": int(
            df["calendar_date"].nunique()
        ),

        "forward_filled": int(
            df["is_forward_filled"].sum()
        ),

        "max_staleness_days": int(
            df["staleness_days"].max()
        ),

        "stale_records": int(
            (df["staleness_days"] > max_staleness).sum()
        ),

        "missing_change_7d": int(
            df["change_7d"].isna().sum()
        ),

        "missing_change_30d": int(
            df["change_30d"].isna().sum()
        ),

        "missing_volatility_30d": int(
            df["volatility_30d"].isna().sum()
        )
    }

    logger.info(
        "Silver exchange rate processing completed: %s",
        stats
    )

    return stats

# if __name__ == "__main__":

#     from src.utils.logger import setup_logging
#     from src.database.init_db import init_database

#     setup_logging()

#     init_database()

#     process_exchange_rates()