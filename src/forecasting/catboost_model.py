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
from src.utils.logger import get_logger


logger = get_logger(__name__)

def train_catboost(
    train,
    config,
    include_exchange=False
):

    features = get_feature_columns(
        config,
        include_exchange=include_exchange
    )

    X_train = train[features]
    y_train = train[TARGET]

    cat_features = [
        column
        for column in features
        if column in CATEGORICAL_FEATURES
    ]

    model_config = config["forecasting"]["catboost"]

    model = CatBoostRegressor(
        iterations=model_config["iterations"],
        depth=model_config["depth"],
        learning_rate=model_config["learning_rate"],
        loss_function=model_config["loss_function"],
        verbose=model_config["verbose"],
        random_seed=config["project"]["random_state"],
        allow_writing_files=False,
        task_type="CPU"
    )

    logger.info(
        "Training CatBoost: rows=%d, features=%d, "
        "include_exchange=%s",
        len(X_train),
        len(features),
        include_exchange
    )

    start_time = time.perf_counter()

    model.fit(
        X_train,
        y_train,
        cat_features=cat_features
    )

    elapsed = time.perf_counter() - start_time

    logger.info(
        "CatBoost training completed in %.2f seconds",
        elapsed
    )

    return model

def train_catboost(
    train,
    config,
    include_exchange=False
):

    features = get_feature_columns(
        config,
        include_exchange=include_exchange
    )

    X_train = train[features]
    y_train = train[TARGET]

    cat_features = [
        column
        for column in features
        if column in CATEGORICAL_FEATURES
    ]

    model_config = config["forecasting"]["catboost"]

    model = CatBoostRegressor(
        iterations=model_config["iterations"],
        depth=model_config["depth"],
        learning_rate=model_config["learning_rate"],
        loss_function=model_config["loss_function"],
        verbose=model_config["verbose"],
        random_seed=config["project"]["random_state"],
        allow_writing_files=False,
        task_type="CPU"
    )

    logger.info(
        "Training CatBoost: rows=%d, features=%d, "
        "include_exchange=%s",
        len(X_train),
        len(features),
        include_exchange
    )

    start_time = time.perf_counter()

    model.fit(
        X_train,
        y_train,
        cat_features=cat_features
    )

    elapsed = time.perf_counter() - start_time

    logger.info(
        "CatBoost training completed in %.2f seconds",
        elapsed
    )

    return model

def predict_catboost(
    model,
    test,
    config,
    include_exchange=False
):

    features = get_feature_columns(
        config,
        include_exchange=include_exchange
    )

    X_test = test[features]

    predictions = model.predict(X_test)

    predictions = np.maximum(
        predictions,
        0.0
    )

    return predictions

def get_feature_importance(model):

    importance = pd.DataFrame({
        "feature": model.feature_names_,
        "importance": model.get_feature_importance()
    })

    importance = (
        importance
        .sort_values(
            "importance",
            ascending=False
        )
        .reset_index(drop=True)
    )

    return importance

def run_catboost(
    train,
    test,
    config,
    include_exchange=False
):

    model = train_catboost(
        train,
        config,
        include_exchange=include_exchange
    )

    predictions = predict_catboost(
        model,
        test,
        config,
        include_exchange=include_exchange
    )

    metrics = calculate_metrics(
        test[TARGET],
        predictions
    )

    logger.info(
        "CatBoost evaluation completed: "
        "include_exchange=%s, metrics=%s",
        include_exchange,
        metrics
    )

    return model, predictions, metrics


if __name__ == "__main__":

    from src.utils.logger import setup_logging

    setup_logging()

    config = load_config()

    train, test, stats = prepare_datasets()

    experiments = {
        "CatBoost": False,
        "CatBoost + FX": True
    }

    comparison = []

    for model_name, include_exchange in experiments.items():

        print(f"\n===== {model_name} =====")

        model, predictions, metrics = run_catboost(
            train,
            test,
            config,
            include_exchange=include_exchange
        )

        features = get_feature_columns(
            config,
            include_exchange=include_exchange
        )

        print("\n===== MODEL INFORMATION =====")

        print("Train rows:", len(train))
        print("Test rows:", len(test))
        print("Features:", len(features))
        print("Predictions:", len(predictions))

        print("\n===== MODEL METRICS =====")

        for name, value in metrics.items():

            print(f"{name}: {value:.4f}")

        print("\n===== PREDICTION STATISTICS =====")

        print(
            "Min:",
            round(float(predictions.min()), 4)
        )

        print(
            "Max:",
            round(float(predictions.max()), 4)
        )

        print(
            "Mean:",
            round(float(predictions.mean()), 4)
        )

        print(
            "Median:",
            round(float(np.median(predictions)), 4)
        )

        print("\n===== FEATURE IMPORTANCE =====")

        importance = get_feature_importance(model)

        print(
            importance.to_string(index=False)
        )

        print("\n===== PREDICTION EXAMPLES =====")

        examples = test[
            ["source_site", "id", TARGET]
        ].head(10).copy()

        examples["predicted_days"] = (
            predictions[:len(examples)]
        )

        examples["absolute_error"] = (
            examples[TARGET]
            - examples["predicted_days"]
        ).abs()

        print(
            examples.to_string(index=False)
        )

        comparison.append({
            "model": model_name,
            "features": len(features),
            **metrics
        })

    print("\n===== MODEL COMPARISON =====")

    comparison_df = pd.DataFrame(comparison)

    print(
        comparison_df.to_string(
            index=False,
            float_format=lambda x: f"{x:.4f}"
        )
    )