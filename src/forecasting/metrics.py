import numpy as np

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    median_absolute_error,
    r2_score
)


def calculate_metrics(y_true, y_pred):

    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)

    if y_true.shape != y_pred.shape:

        raise ValueError(
            "Actual and predicted values have different shapes"
        )

    if len(y_true) == 0:

        raise ValueError(
            "Empty evaluation dataset"
        )

    if not np.isfinite(y_true).all():

        raise ValueError(
            "Invalid actual values"
        )

    if not np.isfinite(y_pred).all():

        raise ValueError(
            "Invalid predicted values"
        )

    metrics = {
        "MAE": float(
            mean_absolute_error(y_true, y_pred)
        ),

        "RMSE": float(
            np.sqrt(
                mean_squared_error(y_true, y_pred)
            )
        ),

        "MedAE": float(
            median_absolute_error(y_true, y_pred)
        ),

        "R2": float(
            r2_score(y_true, y_pred)
        )
    }

    return metrics

