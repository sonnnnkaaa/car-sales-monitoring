import pandas as pd

from src.database.connection import database_session
from src.database.metadata import utc_now
from src.utils.config import load_config
from src.utils.logger import get_logger


logger = get_logger(__name__)


CAR_COLUMNS = [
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


RATE_FEATURES = [
    "rate",
    "change_7d",
    "change_30d",
    "volatility_30d"
]

def read_silver_cars():

    with database_session() as connection:

        df = pd.read_sql_query(
            f"""
            SELECT {", ".join(CAR_COLUMNS)}
            FROM silver_cars
            """,
            connection
        )

    logger.info(
        "Read %d car records from Silver",
        len(df)
    )

    return df


def read_silver_exchange_rates():

    with database_session() as connection:

        df = pd.read_sql_query(
            """
            SELECT
                calendar_date,
                base_currency,
                quote_currency,
                rate,
                change_7d,
                change_30d,
                volatility_30d,
                staleness_days
            FROM silver_exchange_rates
            """,
            connection
        )

    logger.info(
        "Read %d exchange rate records from Silver",
        len(df)
    )

    return df

def prepare_exchange_features(df, config):

    source_config = config["sources"]["exchange_rates"]

    base_currency = source_config["base_currency"]
    currencies = source_config["currencies"]

    max_staleness = config["quality"][
        "exchange_rates"
    ]["max_staleness_days"]

    df = df.loc[
        (df["base_currency"] == base_currency)
        & df["quote_currency"].isin(currencies)
        & (df["staleness_days"] <= max_staleness)
    ].copy()

    wide = df.pivot(
        index="calendar_date",
        columns="quote_currency",
        values=RATE_FEATURES
    )

    column_names = []

    for feature, currency in wide.columns:

        currency = currency.lower()

        if feature == "rate":

            name = (
                f"{base_currency.lower()}_{currency}"
            )

        else:

            name = f"{currency}_{feature}"

        column_names.append(name)

    wide.columns = column_names

    wide = wide.reset_index()

    logger.info(
        "Prepared %d daily exchange rate records",
        len(wide)
    )

    return wide

def merge_features(cars, rates):

    cars = cars.copy()

    cars["exchange_date"] = (
        pd.to_datetime(cars["observation_date"])
        - pd.Timedelta(days=1)
    ).dt.strftime("%Y-%m-%d")

    result = cars.merge(
        rates,
        left_on="exchange_date",
        right_on="calendar_date",
        how="left",
        validate="many_to_one"
    )

    result = result.drop(
        columns=[
            "exchange_date",
            "calendar_date"
        ]
    )

    if len(result) != len(cars):

        raise ValueError(
            "Row count changed after merging features"
        )

    result["created_at"] = utc_now()

    logger.info(
        "Merged car and exchange rate data: %d rows",
        len(result)
    )

    return result

def save_gold_features(df, batch_size=10000):

    columns = df.columns.tolist()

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
        INSERT INTO gold_car_features (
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
                "Saved %d Gold records",
                len(batch)
            )

    logger.info(
        "Saved %d records to gold_car_features",
        len(df)
    )

def build_gold_features():

    logger.info("Starting Gold feature generation")

    config = load_config()

    cars = read_silver_cars()
    rates = read_silver_exchange_rates()

    if cars.empty:

        raise ValueError(
            "silver_cars contains no records"
        )

    if rates.empty:

        raise ValueError(
            "silver_exchange_rates contains no records"
        )

    rates = prepare_exchange_features(
        rates,
        config
    )

    exchange_columns = [
        column
        for column in rates.columns
        if column != "calendar_date"
    ]

    df = merge_features(cars, rates)

    missing_exchange = df[
        exchange_columns
    ].isna().any(axis=1)

    if missing_exchange.any():

        logger.warning(
            "Records with missing exchange features: %d",
            missing_exchange.sum()
        )

    save_gold_features(
        df,
        batch_size=config["sources"]["cars"]["batch_size"]
    )

    stats = {
        "rows_processed": len(df),

        "exchange_features": len(exchange_columns),

        "missing_exchange_features": int(
            missing_exchange.sum()
        ),

        "valid_for_training": int(
            df["is_valid_for_training"].sum()
        )
    }

    logger.info(
        "Gold feature generation completed: %s",
        stats
    )

    return stats

# if __name__ == "__main__":

#     from src.utils.logger import setup_logging
#     from src.database.init_db import init_database

#     setup_logging()

#     init_database()

#     build_gold_features()