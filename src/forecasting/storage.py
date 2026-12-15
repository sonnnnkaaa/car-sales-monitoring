import json

import numpy as np

from src.database.connection import database_session
from src.database.metadata import utc_now

from src.utils.config import load_config, get_path
from src.utils.logger import get_logger

from src.forecasting.dataset import TARGET


logger = get_logger(__name__)

def save_model_file(
    model,
    model_name,
    run_id
):

    config = load_config()

    relative_dir = (
        f"{config['paths']['models']}/run_{run_id}"
    )

    model_dir = get_path(relative_dir)

    model_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    if model_name == "baseline":

        filename = "baseline.json"

        file_path = model_dir / filename

        with open(
            file_path,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                model,
                file,
                ensure_ascii=False,
                indent=2
            )

    else:

        filename = f"{model_name}.cbm"

        file_path = model_dir / filename

        model.save_model(
            str(file_path)
        )

    relative_path = (
        f"{relative_dir}/{filename}"
    )

    logger.info(
        "Model saved: %s",
        relative_path
    )

    return relative_path

def insert_model_run(
    connection,
    run_id,
    model_name,
    features,
    model_path,
    parameters,
    stats
):

    cursor = connection.execute(
        """
        INSERT INTO gold_model_runs (
            run_id,
            model_name,
            feature_set,
            model_path,
            parameters,
            train_rows,
            test_rows,
            train_start,
            train_end,
            test_start,
            test_end,
            trained_at
        )
        VALUES (
            ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?
        )
        """,
        (
            run_id,
            model_name,

            json.dumps(
                features,
                ensure_ascii=False
            ),

            model_path,

            json.dumps(
                parameters,
                ensure_ascii=False
            ),

            stats["train_rows"],
            stats["test_rows"],
            stats["train_start"],
            stats["train_end"],
            stats["test_start"],
            stats["test_end"],
            utc_now()
        )
    )

    model_run_id = cursor.lastrowid

    return model_run_id

def insert_predictions(
    connection,
    model_run_id,
    test,
    predictions,
    batch_size=10000
):

    predictions = np.asarray(
        predictions,
        dtype=float
    )

    if predictions.shape != (len(test),):

        raise ValueError(
            "Prediction count or shape mismatch"
        )

    if not np.isfinite(predictions).all():

        raise ValueError(
            "Invalid prediction values"
        )

    if (predictions < 0).any():

        raise ValueError(
            "Negative prediction values"
        )

    query = """
        INSERT INTO gold_predictions (
            model_run_id,
            source_site,
            car_id,
            actual_days,
            predicted_days,
            predicted_at
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """

    predicted_at = utc_now()

    rows_inserted = 0

    for start in range(
        0,
        len(test),
        batch_size
    ):

        end = start + batch_size

        batch = test.iloc[start:end]

        batch_predictions = predictions[start:end]

        records = []

        for row, prediction in zip(
            batch[
                ["source_site", "id", TARGET]
            ].itertuples(
                index=False,
                name=None
            ),
            batch_predictions
        ):

            source_site, car_id, actual_days = row

            records.append((
                model_run_id,
                source_site,
                car_id,
                float(actual_days),
                float(prediction),
                predicted_at
            ))

        connection.executemany(
            query,
            records
        )

        rows_inserted += len(records)

    return rows_inserted

def insert_metrics(
    connection,
    model_run_id,
    metrics
):

    records = [
        (
            model_run_id,
            metric_name,
            float(metric_value)
        )
        for metric_name, metric_value
        in metrics.items()
    ]

    connection.executemany(
        """
        INSERT INTO gold_model_metrics (
            model_run_id,
            metric_name,
            metric_value
        )
        VALUES (?, ?, ?)
        """,
        records
    )

    return len(records)

def save_model_results(
    run_id,
    model_name,
    model,
    features,
    parameters,
    stats,
    test,
    predictions,
    metrics
):

    model_path = save_model_file(
        model,
        model_name,
        run_id
    )

    try:

        with database_session() as connection:

            model_run_id = insert_model_run(
                connection,
                run_id,
                model_name,
                features,
                model_path,
                parameters,
                stats
            )

            prediction_count = insert_predictions(
                connection,
                model_run_id,
                test,
                predictions
            )

            metric_count = insert_metrics(
                connection,
                model_run_id,
                metrics
            )

    except Exception:

        get_path(model_path).unlink(
            missing_ok=True
        )

        raise

    result = {
        "model_run_id": model_run_id,
        "model_name": model_name,
        "model_path": model_path,
        "predictions_saved": prediction_count,
        "metrics_saved": metric_count
    }

    logger.info(
        "Model results saved: %s",
        result
    )

    return result