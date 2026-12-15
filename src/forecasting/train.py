import pandas as pd

from src.database.lineage import (
    register_forecasting_lineage
)

from src.forecasting.dataset import (
    prepare_datasets,
    get_feature_columns
)

from src.forecasting.baseline import run_baseline

from src.forecasting.catboost_model import run_catboost

from src.forecasting.storage import save_model_results

from src.database.init_db import init_database

from src.database.metadata import (
    start_etl_run,
    finish_etl_run
)

from src.utils.config import load_config

from src.utils.logger import (
    setup_logging,
    get_logger
)


logger = get_logger(__name__)

def train_models(run_id):

    config = load_config()

    logger.info(
        "Starting forecasting stage"
    )

    register_forecasting_lineage()

    train, test, stats = prepare_datasets()

    results = []

    # ========================================
    # 1. BASELINE
    # ========================================

    logger.info("Training Baseline")

    model, predictions, metrics = run_baseline(
        train,
        test,
        config
    )

    saved = save_model_results(
        run_id=run_id,
        model_name="baseline",
        model=model,
        features=[],
        parameters=model,
        stats=stats,
        test=test,
        predictions=predictions,
        metrics=metrics
    )

    results.append({
        **saved,
        "features": 0,
        **metrics
    })

    # ========================================
    # 2. CATBOOST И CATBOOST + FX
    # ========================================

    experiments = {
        "catboost": False,
        "catboost_fx": True
    }

    for model_name, include_exchange in experiments.items():

        logger.info(
            "Training %s",
            model_name
        )

        features = get_feature_columns(
            config,
            include_exchange=include_exchange
        )

        model, predictions, metrics = run_catboost(
            train,
            test,
            config,
            include_exchange=include_exchange
        )

        parameters = model.get_all_params()

        saved = save_model_results(
            run_id=run_id,
            model_name=model_name,
            model=model,
            features=features,
            parameters=parameters,
            stats=stats,
            test=test,
            predictions=predictions,
            metrics=metrics
        )

        results.append({
            **saved,
            "features": len(features),
            **metrics
        })

    # ========================================
    # 3. СРАВНЕНИЕ МОДЕЛЕЙ
    # ========================================

    comparison = pd.DataFrame(results)

    comparison_columns = [
        "model_name",
        "model_run_id",
        "features",
        "MAE",
        "RMSE",
        "MedAE",
        "R2"
    ]

    print("\n===== FINAL MODEL COMPARISON =====")

    print(
        comparison[comparison_columns].to_string(
            index=False,
            float_format=lambda x: f"{x:.4f}"
        )
    )

    summary = {
        "models_trained": len(results),

        "train_rows": len(train),

        "test_rows": len(test),

        "predictions_saved": sum(
            result["predictions_saved"]
            for result in results
        ),

        "metrics_saved": sum(
            result["metrics_saved"]
            for result in results
        ),

        "best_model_by_mae": min(
            results,
            key=lambda result: result["MAE"]
        )["model_name"],

        "results": results
    }

    logger.info(
        "Forecasting stage completed: %s",
        summary
    )

    return summary

def main():

    setup_logging()

    init_database()

    run_id = start_etl_run()

    logger.info(
        "Forecasting run ID: %d",
        run_id
    )

    try:

        results = train_models(run_id)

        finish_etl_run(
            run_id,
            status="success"
        )

        print("\n===== FORECASTING SUMMARY =====")

        for key, value in results.items():

            if key != "results":

                print(f"{key}: {value}")

        return 0

    except Exception as error:

        finish_etl_run(
            run_id,
            status="failed",
            error_message=str(error)
        )

        logger.exception(
            "Forecasting stage failed"
        )

        return 1


if __name__ == "__main__":

    raise SystemExit(main())