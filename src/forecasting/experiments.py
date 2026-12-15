import time

import numpy as np
import pandas as pd

from catboost import CatBoostRegressor

from src.forecasting.dataset import (
    prepare_datasets,
    get_feature_columns,
    CATEGORICAL_FEATURES,
    TARGET
)

from src.forecasting.metrics import calculate_metrics

from src.utils.config import load_config
from src.utils.logger import setup_logging


def run_experiment(
    train,
    test,
    config,
    name,
    features,
    loss_function="MAE"
):

    print(f"\n===== {name} =====")

    model_config = config["forecasting"]["catboost"]

    cat_features = [
        column
        for column in features
        if column in CATEGORICAL_FEATURES
    ]

    model = CatBoostRegressor(
        iterations=model_config["iterations"],
        depth=model_config["depth"],
        learning_rate=model_config["learning_rate"],
        loss_function=loss_function,
        verbose=model_config["verbose"],
        random_seed=config["project"]["random_state"],
        allow_writing_files=False,
        task_type="CPU"
    )

    start_time = time.perf_counter()

    model.fit(
        train[features],
        train[TARGET],
        cat_features=cat_features
    )

    predictions = model.predict(
        test[features]
    )

    predictions = np.maximum(
        predictions,
        0.0
    )

    metrics = calculate_metrics(
        test[TARGET],
        predictions
    )

    elapsed = time.perf_counter() - start_time

    result = {
        "model": name,
        "features": len(features),
        **metrics,
        "mean_prediction": float(predictions.mean()),
        "max_prediction": float(predictions.max()),
        "time_sec": elapsed
    }

    print("\n===== RESULTS =====")

    for key, value in result.items():

        if isinstance(value, float):
            print(f"{key}: {value:.4f}")
        else:
            print(f"{key}: {value}")

    return result


if __name__ == "__main__":

    setup_logging()

    config = load_config()

    train, test, stats = prepare_datasets()

    car_features = get_feature_columns(
        config,
        include_exchange=False
    )

    if "mileage_km" not in car_features:
        car_features.append("mileage_km")

    # Эксперимент № 1.
    # Исключение пробега

    features_without_mileage = [
        column
        for column in car_features
        if column != "mileage_km"
    ]

    # Эксперимент № 3.
    # Только текущие валютные курсы

    source_config = config["sources"]["exchange_rates"]

    base = source_config["base_currency"].lower()

    rate_features = [
        f"{base}_{currency.lower()}"
        for currency in source_config["currencies"]
    ]

    experiments = [
        {
            "name": "CatBoost without mileage",
            "features": features_without_mileage,
            "loss_function": "MAE"
        },
        {
            "name": "CatBoost RMSE",
            "features": car_features,
            "loss_function": "RMSE"
        },
        {
            "name": "CatBoost rates only",
            "features": car_features + rate_features,
            "loss_function": "MAE"
        }
    ]

    results = []

    for experiment in experiments:

        result = run_experiment(
            train,
            test,
            config,
            **experiment
        )

        results.append(result)

    print("\n===== EXPERIMENT COMPARISON =====")

    comparison = pd.DataFrame(results)

    print(
        comparison.to_string(
            index=False,
            float_format=lambda x: f"{x:.4f}"
        )
    )