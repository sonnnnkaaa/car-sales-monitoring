-- ==========================================
-- ETL metadata
-- ==========================================

CREATE TABLE IF NOT EXISTS etl_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL
        CHECK (status IN (
            'running', 'success', 'failed', 'partial'
        )),
    error_message TEXT
);


CREATE TABLE IF NOT EXISTS load_runs (
    load_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    source_name TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL
        CHECK (status IN (
            'running', 'success', 'failed', 'skipped'
        )),
    rows_received INTEGER DEFAULT 0,
    rows_inserted INTEGER DEFAULT 0,
    rows_updated INTEGER DEFAULT 0,
    rows_skipped INTEGER DEFAULT 0,
    source_version TEXT,
    error_message TEXT,

    FOREIGN KEY (run_id)
        REFERENCES etl_runs(run_id)
);


CREATE TABLE IF NOT EXISTS quality_checks (
    check_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    table_name TEXT NOT NULL,
    check_name TEXT NOT NULL,
    check_type TEXT NOT NULL,
    checked_at TEXT NOT NULL,
    total_rows INTEGER NOT NULL,
    failed_rows INTEGER NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN (
            'passed', 'warning', 'failed'
        )),
    details TEXT,

    FOREIGN KEY (run_id)
        REFERENCES etl_runs(run_id)
);


CREATE TABLE IF NOT EXISTS data_lineage (
    lineage_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_name TEXT NOT NULL,
    source_field TEXT NOT NULL,
    target_table TEXT NOT NULL,
    target_field TEXT NOT NULL,
    transformation TEXT NOT NULL,
    description TEXT,

    UNIQUE (
        source_name,
        source_field,
        target_table,
        target_field
    )
);


-- ==========================================
-- Bronze layer
-- ==========================================

CREATE TABLE IF NOT EXISTS bronze_cars (
    id TEXT NOT NULL,
    source_site TEXT NOT NULL,
    seller_country TEXT,
    make TEXT,
    model TEXT,
    model_group TEXT,
    version TEXT,
    price_eur REAL,
    previous_price_eur REAL,
    price_drop_eur REAL,
    price_evaluation TEXT,
    mileage_km INTEGER,
    first_registration TEXT,
    reg_year INTEGER,
    power_hp REAL,
    fuel TEXT,
    transmission TEXT,
    body_type TEXT,
    color TEXT,
    seller_city TEXT,
    accident_free REAL,
    first_seen_at TEXT,
    delisted_at TEXT,
    days_on_market REAL,

    loaded_at TEXT NOT NULL,
    load_id INTEGER NOT NULL,

    PRIMARY KEY (source_site, id),

    FOREIGN KEY (load_id)
        REFERENCES load_runs(load_id)
);


CREATE TABLE IF NOT EXISTS bronze_exchange_rates (
    rate_date TEXT NOT NULL,
    base_currency TEXT NOT NULL,
    quote_currency TEXT NOT NULL,
    rate REAL,

    loaded_at TEXT NOT NULL,
    load_id INTEGER NOT NULL,

    PRIMARY KEY (
        rate_date,
        base_currency,
        quote_currency
    ),

    FOREIGN KEY (load_id)
        REFERENCES load_runs(load_id)
);


-- ==========================================
-- Silver layer
-- ==========================================

CREATE TABLE IF NOT EXISTS ref_category_mapping (
    field_name TEXT NOT NULL,
    raw_value TEXT NOT NULL,
    normalized_value TEXT NOT NULL,

    PRIMARY KEY (field_name, raw_value)
);


CREATE TABLE IF NOT EXISTS silver_cars (
    id TEXT NOT NULL,
    source_site TEXT NOT NULL,
    seller_country TEXT,
    make TEXT,
    model TEXT,
    price_eur REAL,
    mileage_km INTEGER,
    reg_year INTEGER,
    vehicle_age INTEGER,
    power_hp REAL,
    fuel TEXT,
    transmission TEXT,
    body_type TEXT,
    color TEXT,
    accident_free INTEGER
        CHECK (accident_free IN (0, 1)),

    first_seen_at TEXT NOT NULL,
    delisted_at TEXT NOT NULL,
    observation_date TEXT NOT NULL,
    days_on_market REAL NOT NULL,
    calculated_duration REAL NOT NULL,
    duration_difference REAL NOT NULL,

    is_zero_duration INTEGER NOT NULL
        CHECK (is_zero_duration IN (0, 1)),
    is_price_anomaly INTEGER NOT NULL
        CHECK (is_price_anomaly IN (0, 1)),
    is_mileage_anomaly INTEGER NOT NULL
        CHECK (is_mileage_anomaly IN (0, 1)),
    is_valid_for_training INTEGER NOT NULL
        CHECK (is_valid_for_training IN (0, 1)),

    processed_at TEXT NOT NULL,

    PRIMARY KEY (source_site, id),

    FOREIGN KEY (source_site, id)
        REFERENCES bronze_cars(source_site, id)
);


CREATE TABLE IF NOT EXISTS silver_exchange_rates (
    calendar_date TEXT NOT NULL,
    rate_date TEXT NOT NULL,
    base_currency TEXT NOT NULL,
    quote_currency TEXT NOT NULL,
    rate REAL NOT NULL CHECK (rate > 0),

    change_7d REAL,
    change_30d REAL,
    volatility_30d REAL,

    staleness_days INTEGER NOT NULL,
    is_forward_filled INTEGER NOT NULL
        CHECK (is_forward_filled IN (0, 1)),

    processed_at TEXT NOT NULL,

    PRIMARY KEY (
        calendar_date,
        base_currency,
        quote_currency
    ),

    FOREIGN KEY (
        rate_date,
        base_currency,
        quote_currency
    )
    REFERENCES bronze_exchange_rates (
        rate_date,
        base_currency,
        quote_currency
    )
);


-- ==========================================
-- Gold layer: feature mart
-- ==========================================

CREATE TABLE IF NOT EXISTS gold_car_features (
    id TEXT NOT NULL,
    source_site TEXT NOT NULL,
    observation_date TEXT NOT NULL,

    seller_country TEXT,
    make TEXT,
    model TEXT,
    price_eur REAL,
    mileage_km INTEGER,
    vehicle_age INTEGER,
    power_hp REAL,
    fuel TEXT,
    transmission TEXT,
    body_type TEXT,
    color TEXT,
    accident_free INTEGER,

    eur_usd REAL,
    eur_gbp REAL,
    eur_chf REAL,
    eur_pln REAL,
    eur_jpy REAL,
    eur_cny REAL,

    usd_change_7d REAL,
    gbp_change_7d REAL,
    chf_change_7d REAL,
    pln_change_7d REAL,
    jpy_change_7d REAL,
    cny_change_7d REAL,

    usd_change_30d REAL,
    gbp_change_30d REAL,
    chf_change_30d REAL,
    pln_change_30d REAL,
    jpy_change_30d REAL,
    cny_change_30d REAL,

    usd_volatility_30d REAL,
    gbp_volatility_30d REAL,
    chf_volatility_30d REAL,
    pln_volatility_30d REAL,
    jpy_volatility_30d REAL,
    cny_volatility_30d REAL,

    days_on_market REAL NOT NULL,
    is_valid_for_training INTEGER NOT NULL,
    created_at TEXT NOT NULL,

    PRIMARY KEY (source_site, id),

    FOREIGN KEY (source_site, id)
        REFERENCES silver_cars(source_site, id)
);


CREATE TABLE IF NOT EXISTS gold_market_daily (
    observation_date TEXT NOT NULL,
    seller_country TEXT NOT NULL,
    make TEXT NOT NULL,

    listing_count INTEGER NOT NULL,
    valid_listing_count INTEGER NOT NULL,
    avg_price REAL,
    median_price REAL,
    avg_days_on_market REAL,
    median_days_on_market REAL,
    zero_duration_count INTEGER NOT NULL,

    created_at TEXT NOT NULL,

    PRIMARY KEY (
        observation_date,
        seller_country,
        make
    )
);


-- ==========================================
-- Gold layer: forecasting
-- ==========================================

CREATE TABLE IF NOT EXISTS gold_model_runs (
    model_run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,

    model_name TEXT NOT NULL,
    feature_set TEXT NOT NULL,
    model_path TEXT,
    parameters TEXT,

    train_rows INTEGER NOT NULL,
    test_rows INTEGER NOT NULL,
    train_start TEXT,
    train_end TEXT,
    test_start TEXT,
    test_end TEXT,

    trained_at TEXT NOT NULL,

    FOREIGN KEY (run_id)
        REFERENCES etl_runs(run_id)
);


CREATE TABLE IF NOT EXISTS gold_predictions (
    prediction_id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_run_id INTEGER NOT NULL,

    source_site TEXT NOT NULL,
    car_id TEXT NOT NULL,

    actual_days REAL,
    predicted_days REAL NOT NULL,
    predicted_at TEXT NOT NULL,

    UNIQUE (
        model_run_id,
        source_site,
        car_id
    ),

    FOREIGN KEY (model_run_id)
        REFERENCES gold_model_runs(model_run_id),

    FOREIGN KEY (source_site, car_id)
        REFERENCES gold_car_features(source_site, id)
);


CREATE TABLE IF NOT EXISTS gold_model_metrics (
    model_run_id INTEGER NOT NULL,
    metric_name TEXT NOT NULL,
    metric_value REAL NOT NULL,

    PRIMARY KEY (model_run_id, metric_name),

    FOREIGN KEY (model_run_id)
        REFERENCES gold_model_runs(model_run_id)
);


-- ==========================================
-- Indexes
-- ==========================================

CREATE INDEX IF NOT EXISTS idx_bronze_cars_first_seen
ON bronze_cars(first_seen_at);

CREATE INDEX IF NOT EXISTS idx_silver_cars_date
ON silver_cars(observation_date);

CREATE INDEX IF NOT EXISTS idx_silver_cars_country
ON silver_cars(seller_country);

CREATE INDEX IF NOT EXISTS idx_silver_cars_make
ON silver_cars(make);

CREATE INDEX IF NOT EXISTS idx_gold_features_date
ON gold_car_features(observation_date);

CREATE INDEX IF NOT EXISTS idx_gold_features_valid
ON gold_car_features(is_valid_for_training);

CREATE INDEX IF NOT EXISTS idx_load_runs_source
ON load_runs(source_name, started_at);

CREATE INDEX IF NOT EXISTS idx_quality_checks_run
ON quality_checks(run_id);

CREATE INDEX IF NOT EXISTS idx_model_runs_etl
ON gold_model_runs(run_id);
