import pandas as pd
import numpy as np

from src.database.connection import database_session
from src.utils.config import load_config
from src.utils.logger import get_logger


logger = get_logger(__name__)


CATEGORICAL_FEATURES = [
    "seller_country",
    "source_site",
    "make",
    "model",
    "fuel",
    "transmission",
    "body_type",
    "color"
]


NUMERIC_FEATURES = [
    "vehicle_age",
    "power_hp"
]


CAR_FEATURES = (
    CATEGORICAL_FEATURES
    + NUMERIC_FEATURES
)


TARGET = "days_on_market"

def get_exchange_features(config):

    source_config = config["sources"]["exchange_rates"]

    base = source_config["base_currency"].lower()

    features = []

    for currency in source_config["currencies"]:

        prefix = currency.lower()

        features.extend([
            f"{base}_{prefix}",
            f"{prefix}_change_7d",
            f"{prefix}_change_30d",
            f"{prefix}_volatility_30d"
        ])

    return features

def read_forecasting_data(config):

    exchange_features = get_exchange_features(
        config
    )

    columns = [
        "id",
        "observation_date",
        "mileage_km"
    ] + CAR_FEATURES + exchange_features + [TARGET]

    select_columns = ", ".join(
        f"g.{column}"
        for column in columns
    )

    query = f"""
        SELECT
            {select_columns},
            s.first_seen_at,
            s.delisted_at
        FROM gold_car_features g
        JOIN silver_cars s
            ON g.source_site = s.source_site
            AND g.id = s.id
        WHERE g.is_valid_for_training = 1
        ORDER BY
            g.observation_date,
            g.source_site,
            g.id
    """

    with database_session() as connection:

        df = pd.read_sql_query(
            query,
            connection
        )

    logger.info(
        "Read %d records for forecasting",
        len(df)
    )

    return df

def prepare_data(df, config):

    df = df.copy()

    missing_category = config["processing"][
        "missing_category"
    ]

    exchange_features = get_exchange_features(
        config
    )

    for column in CATEGORICAL_FEATURES:

        df[column] = (
            df[column]
            .fillna(missing_category)
            .astype(str)
        )

    for column in NUMERIC_FEATURES + ["mileage_km"] + exchange_features:

        df[column] = (
            pd.to_numeric(
                df[column],
                errors="coerce"
            )
            .replace(
                [np.inf, -np.inf],
                np.nan
            )
            .astype(float)
        )

    df[TARGET] = pd.to_numeric(
        df[TARGET],
        errors="coerce"
    )

    for column in [
        "observation_date",
        "first_seen_at",
        "delisted_at"
    ]:

        df[column] = pd.to_datetime(
            df[column],
            format="mixed",
            errors="coerce",
            utc=True
        )

    if df[
        [
            "observation_date",
            "first_seen_at",
            "delisted_at",
            TARGET
        ]
    ].isna().any().any():

        raise ValueError(
            "Missing dates or target values"
        )

    if not np.isfinite(df[TARGET]).all():

        raise ValueError(
            "Non-finite target values"
        )

    if (df[TARGET] < 0).any():

        raise ValueError(
            "Negative target values"
        )

    if (
        df["delisted_at"] < df["first_seen_at"]
    ).any():

        raise ValueError(
            "Invalid observation periods"
        )

    if df[exchange_features].isna().any().any():

        raise ValueError(
            "Missing exchange rate features"
        )

    logger.info(
        "Forecasting data prepared: %d rows",
        len(df)
    )

    return df

def get_split_date(df, test_size):

    if not 0 < test_size < 1:

        raise ValueError(
            "test_size must be between 0 and 1"
        )

    dates = (
        df["observation_date"]
        .sort_values()
        .reset_index(drop=True)
    )

    split_index = int(
        len(dates) * (1 - test_size)
    )

    split_date = dates.iloc[split_index]

    logger.info(
        "Temporal split date: %s",
        split_date
    )

    return split_date

def split_data(df, split_date):

    train_mask = (
        (df["observation_date"] < split_date)
        & (df["delisted_at"] < split_date)
    )

    test_mask = (
        df["observation_date"] >= split_date
    )

    excluded_mask = (
        (df["observation_date"] < split_date)
        & (df["delisted_at"] >= split_date)
    )

    train = df.loc[
        train_mask
    ].copy().reset_index(drop=True)

    test = df.loc[
        test_mask
    ].copy().reset_index(drop=True)

    excluded = df.loc[
        excluded_mask
    ].copy().reset_index(drop=True)

    if train.empty or test.empty:

        raise ValueError(
            "Training or test dataset is empty"
        )

    if (
        len(train)
        + len(test)
        + len(excluded)
        != len(df)
    ):

        raise ValueError(
            "Dataset split row count mismatch"
        )

    logger.info(
        "Dataset split: train=%d, test=%d, excluded=%d",
        len(train),
        len(test),
        len(excluded)
    )

    return train, test, excluded

def get_feature_columns(
    config,
    include_exchange=False
):

    features = CAR_FEATURES.copy()

    if include_exchange:

        features.extend(
            get_exchange_features(config)
        )

    return features

def prepare_datasets():

    logger.info(
        "Starting forecasting dataset preparation"
    )

    config = load_config()

    df = read_forecasting_data(config)

    if df.empty:

        raise ValueError(
            "No valid forecasting records"
        )

    df = prepare_data(df, config)

    split_date = get_split_date(
        df,
        config["forecasting"]["test_size"]
    )

    train, test, excluded = split_data(
        df,
        split_date
    )

    stats = {
        "total_rows": len(df),

        "train_rows": len(train),

        "test_rows": len(test),

        "excluded_rows": len(excluded),

        "split_date": split_date.strftime(
            "%Y-%m-%d"
        ),

        "train_start": train[
            "observation_date"
        ].min().strftime("%Y-%m-%d"),

        "train_end": train[
            "observation_date"
        ].max().strftime("%Y-%m-%d"),

        "test_start": test[
            "observation_date"
        ].min().strftime("%Y-%m-%d"),

        "test_end": test[
            "observation_date"
        ].max().strftime("%Y-%m-%d"),

        "train_target_mean": round(
            float(train[TARGET].mean()), 2
        ),

        "train_target_median": round(
            float(train[TARGET].median()), 2
        ),

        "test_target_mean": round(
            float(test[TARGET].mean()), 2
        ),

        "test_target_median": round(
            float(test[TARGET].median()), 2
        ),

        "car_features": len(CAR_FEATURES),

        "exchange_features": len(
            get_exchange_features(config)
        )
    }

    logger.info(
        "Dataset preparation completed: %s",
        stats
    )

    return train, test, stats

# if __name__ == "__main__":

#     from src.utils.logger import setup_logging

#     setup_logging()

#     train, test, stats = prepare_datasets()

#     print("\n===== DATASET STATISTICS =====")

#     for key, value in stats.items():

#         print(f"{key}: {value}")

#     print("\n===== MISSING VALUES =====")

#     missing = pd.DataFrame({
#         "train": train[
#             CAR_FEATURES
#         ].isna().sum(),

#         "test": test[
#             CAR_FEATURES
#         ].isna().sum()
#     })

#     print(missing)

#     print("\n===== TEMPORAL CHECK =====")

#     print(
#         "Last training delisted_at:",
#         train["delisted_at"].max()
#     )

#     print(
#         "First test first_seen_at:",
#         test["first_seen_at"].min()
#     )