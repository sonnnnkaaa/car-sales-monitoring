import pandas as pd

from src.database.connection import database_session
from src.database.metadata import utc_now
from src.utils.logger import get_logger


logger = get_logger(__name__)


GROUP_COLUMNS = [
    "observation_date",
    "seller_country",
    "make"
]

def read_market_data():

    with database_session() as connection:

        df = pd.read_sql_query(
            """
            SELECT
                observation_date,
                seller_country,
                make,
                price_eur,
                days_on_market,
                is_price_anomaly,
                is_zero_duration,
                is_valid_for_training
            FROM silver_cars
            """,
            connection
        )

    logger.info(
        "Read %d records for market aggregation",
        len(df)
    )

    return df

def calculate_market_aggregates(df):

    df = df.copy()

    df["price_for_aggregation"] = (
        df["price_eur"].where(
            df["is_price_anomaly"] == 0
        )
    )

    df["duration_for_aggregation"] = (
        df["days_on_market"].where(
            df["is_valid_for_training"] == 1
        )
    )

    result = (
        df.groupby(
            GROUP_COLUMNS,
            dropna=False
        )
        .agg(
            listing_count=(
                "days_on_market", "size"
            ),
            valid_listing_count=(
                "is_valid_for_training", "sum"
            ),
            avg_price=(
                "price_for_aggregation", "mean"
            ),
            median_price=(
                "price_for_aggregation", "median"
            ),
            avg_days_on_market=(
                "duration_for_aggregation", "mean"
            ),
            median_days_on_market=(
                "duration_for_aggregation", "median"
            ),
            zero_duration_count=(
                "is_zero_duration", "sum"
            )
        )
        .reset_index()
    )

    result["created_at"] = utc_now()

    logger.info(
        "Calculated %d market aggregates",
        len(result)
    )

    return result

def save_market_aggregates(df):

    columns = df.columns.tolist()

    placeholders = ", ".join(
        ["?"] * len(columns)
    )

    query = f"""
        INSERT INTO gold_market_daily (
            {", ".join(columns)}
        )
        VALUES ({placeholders})
    """

    records = (
        df.astype(object)
        .where(pd.notna(df), None)
        .itertuples(index=False, name=None)
    )

    with database_session() as connection:

        connection.execute(
            "DELETE FROM gold_market_daily"
        )

        connection.executemany(
            query,
            records
        )

    logger.info(
        "Saved %d records to gold_market_daily",
        len(df)
    )

def build_market_aggregates():

    logger.info("Starting market aggregation")

    df = read_market_data()

    if df.empty:

        raise ValueError(
            "silver_cars contains no records"
        )

    result = calculate_market_aggregates(df)

    if result["listing_count"].sum() != len(df):

        raise ValueError(
            "Listing count mismatch after aggregation"
        )

    if (
        result["valid_listing_count"].sum()
        != df["is_valid_for_training"].sum()
    ):

        raise ValueError(
            "Valid listing count mismatch"
        )

    save_market_aggregates(result)

    stats = {
        "source_rows": len(df),

        "aggregate_rows": len(result),

        "total_listings": int(
            result["listing_count"].sum()
        ),

        "valid_listings": int(
            result["valid_listing_count"].sum()
        ),

        "zero_duration": int(
            result["zero_duration_count"].sum()
        ),

        "countries": int(
            result["seller_country"].nunique()
        ),

        "makes": int(
            result["make"].nunique()
        ),

        "observation_days": int(
            result["observation_date"].nunique()
        )
    }

    logger.info(
        "Market aggregation completed: %s",
        stats
    )

    return stats

# if __name__ == "__main__":

#     from src.utils.logger import setup_logging
#     from src.database.init_db import init_database

#     setup_logging()

#     init_database()

#     build_market_aggregates()