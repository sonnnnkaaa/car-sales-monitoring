import numpy as np

from src.forecasting.dataset import (
    prepare_datasets,
    TARGET
)

from src.forecasting.metrics import calculate_metrics

from src.utils.config import load_config
from src.utils.logger import get_logger


logger = get_logger(__name__)

def train_baseline(y_train, strategy="median"):

    y_train = np.asarray(
        y_train,
        dtype=float
    )

    if len(y_train) == 0:

        raise ValueError(
            "Empty training dataset"
        )

    if not np.isfinite(y_train).all():

        raise ValueError(
            "Invalid training target values"
        )

    if strategy == "median":

        value = float(
            np.median(y_train)
        )

    elif strategy == "mean":

        value = float(
            np.mean(y_train)
        )

    else:

        raise ValueError(
            f"Unknown baseline strategy: {strategy}"
        )

    model = {
        "strategy": strategy,
        "value": value
    }

    logger.info(
        "Baseline trained: %s",
        model
    )

    return model

def predict_baseline(model, n_samples):

    predictions = np.full(
        shape=n_samples,
        fill_value=model["value"],
        dtype=float
    )

    return predictions

def run_baseline(train, test, config):

    strategy = config["forecasting"][
        "baseline"
    ]["strategy"]

    model = train_baseline(
        train[TARGET],
        strategy=strategy
    )

    predictions = predict_baseline(
        model,
        len(test)
    )

    metrics = calculate_metrics(
        test[TARGET],
        predictions
    )

    logger.info(
        "Baseline evaluation completed: %s",
        metrics
    )

    return model, predictions, metrics

# if __name__ == "__main__":

#     from src.utils.logger import setup_logging

#     setup_logging()

#     config = load_config()

#     train, test, stats = prepare_datasets()

#     model, predictions, metrics = run_baseline(
#         train,
#         test,
#         config
#     )

#     print("\n===== BASELINE MODEL =====")

#     print("Strategy:", model["strategy"])
#     print("Predicted value:", model["value"])
#     print("Train rows:", len(train))
#     print("Test rows:", len(test))
#     print("Predictions:", len(predictions))

#     print("\n===== MODEL METRICS =====")

#     for name, value in metrics.items():

#         print(f"{name}: {value:.4f}")

#     print("\n===== PREDICTION EXAMPLES =====")

#     examples = test[
#         ["source_site", "id", TARGET]
#     ].head(10).copy()

#     examples["predicted_days"] = predictions[:len(examples)]

#     examples["absolute_error"] = (
#         examples[TARGET]
#         - examples["predicted_days"]
#     ).abs()

#     print(examples.to_string(index=False))