import pandas as pd
import streamlit as st

from src.database.connection import database_session


@st.cache_data(ttl=300, show_spinner=False)
def read_query(query, params=()):

    with database_session() as connection:

        df = pd.read_sql_query(
            query,
            connection,
            params=params
        )

    return df

def get_market_period():

    query = """
        SELECT
            MIN(observation_date) AS min_date,
            MAX(observation_date) AS max_date
        FROM gold_market_daily
    """

    return read_query(query)

def get_countries():

    query = """
        SELECT DISTINCT
            seller_country
        FROM gold_market_daily
        ORDER BY seller_country
    """

    df = read_query(query)

    return df["seller_country"].tolist()

def get_makes(start_date, end_date, countries=()):

    query = """
        SELECT DISTINCT
            make
        FROM gold_market_daily
        WHERE observation_date BETWEEN ? AND ?
    """

    params = [
        str(start_date),
        str(end_date)
    ]

    if countries:

        placeholders = ", ".join(
            ["?"] * len(countries)
        )

        query += f"""
            AND seller_country IN ({placeholders})
        """

        params.extend(countries)

    query += " ORDER BY make"

    df = read_query(query, tuple(params))

    return df["make"].tolist()

def build_market_filter(
    start_date,
    end_date,
    countries=(),
    makes=()
):

    conditions = [
        "observation_date BETWEEN ? AND ?"
    ]

    params = [
        str(start_date),
        str(end_date)
    ]

    if countries:

        placeholders = ", ".join(
            ["?"] * len(countries)
        )

        conditions.append(
            f"seller_country IN ({placeholders})"
        )

        params.extend(countries)

    if makes:

        placeholders = ", ".join(
            ["?"] * len(makes)
        )

        conditions.append(
            f"make IN ({placeholders})"
        )

        params.extend(makes)

    where_clause = " AND ".join(conditions)

    return where_clause, tuple(params)

def get_market_kpis(
    start_date,
    end_date,
    countries=(),
    makes=()
):

    where_clause, params = build_market_filter(
        start_date,
        end_date,
        countries,
        makes
    )

    query = f"""
        SELECT
            COUNT(*) AS listing_count,

            COUNT(DISTINCT seller_country)
                AS country_count,

            COUNT(DISTINCT make)
                AS make_count,

            COALESCE(SUM(is_valid_for_training), 0)
                AS valid_listing_count,

            COALESCE(SUM(is_zero_duration), 0)
                AS zero_duration_count,

            AVG(
                CASE
                    WHEN is_valid_for_training = 1
                    THEN days_on_market
                END
            ) AS avg_days,

            AVG(
                CASE
                    WHEN is_price_anomaly = 0
                    THEN price_eur
                END
            ) AS avg_price

        FROM silver_cars

        WHERE {where_clause}
    """

    df = read_query(query, params)

    return df.iloc[0].to_dict()

def get_median_duration(
    start_date,
    end_date,
    countries=(),
    makes=()
):

    where_clause, params = build_market_filter(
        start_date,
        end_date,
        countries,
        makes
    )

    query = f"""
        SELECT
            days_on_market
        FROM silver_cars
        WHERE {where_clause}
            AND is_valid_for_training = 1
    """

    df = read_query(query, params)

    return df["days_on_market"].median()

def get_market_dynamics(*filters):

    where_clause, params = build_market_filter(*filters)

    query = f"""
        SELECT
            observation_date,

            SUM(listing_count) AS listing_count,

            SUM(valid_listing_count) AS valid_listing_count,

            SUM(avg_days_on_market * valid_listing_count)
                / NULLIF(SUM(valid_listing_count), 0)
                AS avg_days

        FROM gold_market_daily

        WHERE {where_clause}

        GROUP BY observation_date

        ORDER BY observation_date
    """

    return read_query(query, params)

def get_country_distribution(*filters):

    where_clause, params = build_market_filter(*filters)

    query = f"""
        SELECT
            seller_country,
            SUM(listing_count) AS listing_count

        FROM gold_market_daily

        WHERE {where_clause}

        GROUP BY seller_country

        ORDER BY listing_count DESC

        LIMIT 10
    """

    return read_query(query, params)

def get_make_distribution(*filters):

    where_clause, params = build_market_filter(*filters)

    query = f"""
        SELECT
            make,
            SUM(listing_count) AS listing_count

        FROM gold_market_daily

        WHERE {where_clause}

        GROUP BY make

        ORDER BY listing_count DESC

        LIMIT 10
    """

    return read_query(query, params)

def get_duration_distribution(*filters):

    where_clause, params = build_market_filter(*filters)

    query = f"""
        SELECT
            CAST(days_on_market AS INTEGER) AS days,
            COUNT(*) AS listing_count

        FROM silver_cars

        WHERE {where_clause}
            AND is_valid_for_training = 1

        GROUP BY CAST(days_on_market AS INTEGER)

        ORDER BY days
    """

    return read_query(query, params)

def get_fuel_distribution(*filters):

    where_clause, params = build_market_filter(*filters)

    query = f"""
        SELECT
            fuel,
            COUNT(*) AS listing_count

        FROM silver_cars

        WHERE {where_clause}

        GROUP BY fuel

        ORDER BY listing_count DESC
    """

    return read_query(query, params)

def get_exchange_dynamics(start_date, end_date):

    query = """
        SELECT
            calendar_date,
            quote_currency,
            rate

        FROM silver_exchange_rates

        WHERE calendar_date BETWEEN ? AND ?

        ORDER BY calendar_date, quote_currency
    """

    return read_query(
        query,
        (str(start_date), str(end_date))
    )

def get_model_comparison():

    query = """
        SELECT
            m.model_run_id,
            m.model_name,
            m.feature_set,
            m.train_rows,
            m.test_rows,
            m.trained_at,

            MAX(CASE WHEN q.metric_name = 'MAE'
                THEN q.metric_value END) AS MAE,

            MAX(CASE WHEN q.metric_name = 'RMSE'
                THEN q.metric_value END) AS RMSE,

            MAX(CASE WHEN q.metric_name = 'MedAE'
                THEN q.metric_value END) AS MedAE,

            MAX(CASE WHEN q.metric_name = 'R2'
                THEN q.metric_value END) AS R2

        FROM gold_model_runs m

        JOIN gold_model_metrics q
            ON m.model_run_id = q.model_run_id

        WHERE m.run_id = (
            SELECT MAX(run_id)
            FROM gold_model_runs
            WHERE run_id IN (
                SELECT run_id
                FROM etl_runs
                WHERE status = 'success'
            )
        )

        GROUP BY m.model_run_id

        ORDER BY MAE
    """

    return read_query(query)


def get_model_predictions(model_run_id):

    query = """
        SELECT
            actual_days,
            predicted_days

        FROM gold_predictions

        WHERE model_run_id = ?

        ORDER BY RANDOM()

        LIMIT 3000
    """

    return read_query(
        query,
        (int(model_run_id),)
    )

def get_prediction_model():

    query = """
        SELECT
            m.model_run_id,
            m.model_name,
            m.model_path,
            m.feature_set,
            m.trained_at,
            q.metric_value AS MAE

        FROM gold_model_runs m

        JOIN gold_model_metrics q
            ON m.model_run_id = q.model_run_id

        JOIN etl_runs e
            ON m.run_id = e.run_id

        WHERE q.metric_name = 'MAE'
            AND e.status = 'success'
            AND LOWER(m.model_name) LIKE '%catboost%'
            AND LOWER(m.model_path) LIKE '%.cbm'
            AND json_array_length(m.feature_set) <= 11

            AND m.run_id = (
                SELECT MAX(r.run_id)
                FROM gold_model_runs r
                JOIN etl_runs er
                    ON r.run_id = er.run_id
                WHERE er.status = 'success'
            )

        ORDER BY q.metric_value

        LIMIT 1
    """

    return read_query(query)


def get_vehicle_options():

    fields = [
        "seller_country",
        "source_site",
        "make",
        "fuel",
        "transmission",
        "body_type",
        "color"
    ]

    options = {}

    for field in fields:

        query = f"""
            SELECT DISTINCT {field} AS value
            FROM gold_car_features
            WHERE is_valid_for_training = 1
                AND {field} IS NOT NULL
            ORDER BY value
        """

        df = read_query(query)

        options[field] = df["value"].tolist()

    return options


def get_vehicle_models(make):

    query = """
        SELECT DISTINCT model
        FROM gold_car_features
        WHERE make = ?
            AND is_valid_for_training = 1
            AND model IS NOT NULL
        ORDER BY model
    """

    df = read_query(query, (make,))

    return df["model"].tolist()

def get_etl_history():

    query = """
        SELECT
            run_id,
            started_at,
            finished_at,
            status,

            ROUND(
                (julianday(finished_at)
                - julianday(started_at)) * 1440,
                2
            ) AS duration_minutes,

            error_message

        FROM etl_runs

        ORDER BY run_id DESC
    """

    return read_query(query)


def get_load_history(run_id):

    query = """
        SELECT
            source_name,
            status,
            rows_received,
            rows_inserted,
            rows_updated,
            rows_skipped,
            source_version,
            error_message

        FROM load_runs

        WHERE run_id = ?

        ORDER BY load_id
    """

    return read_query(query, (int(run_id),))


def get_quality_results(run_id):

    query = """
        SELECT
            table_name,
            check_name,
            check_type,
            total_rows,
            failed_rows,
            status,
            details

        FROM quality_checks

        WHERE run_id = ?

        ORDER BY
            CASE status
                WHEN 'failed' THEN 1
                WHEN 'warning' THEN 2
                ELSE 3
            END,
            check_id
    """

    return read_query(query, (int(run_id),))


def get_storage_statistics():

    query = """
        SELECT 'Bronze' AS layer,
            'bronze_cars' AS table_name,
            COUNT(*) AS row_count
        FROM bronze_cars

        UNION ALL

        SELECT 'Bronze', 'bronze_exchange_rates',
            COUNT(*)
        FROM bronze_exchange_rates

        UNION ALL

        SELECT 'Silver', 'silver_cars',
            COUNT(*)
        FROM silver_cars

        UNION ALL

        SELECT 'Silver', 'silver_exchange_rates',
            COUNT(*)
        FROM silver_exchange_rates

        UNION ALL

        SELECT 'Gold', 'gold_car_features',
            COUNT(*)
        FROM gold_car_features

        UNION ALL

        SELECT 'Gold', 'gold_market_daily',
            COUNT(*)
        FROM gold_market_daily

        UNION ALL

        SELECT 'Gold', 'gold_model_runs',
            COUNT(*)
        FROM gold_model_runs

        UNION ALL

        SELECT 'Gold', 'gold_predictions',
            COUNT(*)
        FROM gold_predictions

        UNION ALL

        SELECT 'Gold', 'gold_model_metrics',
            COUNT(*)
        FROM gold_model_metrics
    """

    return read_query(query)


def get_model_history():

    query = """
        SELECT
            r.run_id,
            r.model_run_id,
            r.model_name,
            r.trained_at,
            r.train_rows,
            r.test_rows,

            MAX(CASE WHEN m.metric_name = 'MAE'
                THEN m.metric_value END) AS MAE,

            MAX(CASE WHEN m.metric_name = 'RMSE'
                THEN m.metric_value END) AS RMSE,

            MAX(CASE WHEN m.metric_name = 'MedAE'
                THEN m.metric_value END) AS MedAE,

            MAX(CASE WHEN m.metric_name = 'R2'
                THEN m.metric_value END) AS R2

        FROM gold_model_runs r

        JOIN gold_model_metrics m
            ON r.model_run_id = m.model_run_id

        GROUP BY r.model_run_id

        ORDER BY r.run_id DESC, r.model_run_id
    """

    return read_query(query)


def get_lineage():

    query = """
        SELECT
            source_name,
            source_field,
            target_table,
            target_field,
            transformation,
            description

        FROM data_lineage

        ORDER BY target_table, target_field
    """

    return read_query(query)