from src.forecasting.train import train_models
from src.utils.config import load_config
from src.utils.logger import setup_logging, get_logger

from src.database.init_db import init_database
from src.database.metadata import (
    start_etl_run,
    finish_etl_run
)
from src.database.lineage import register_data_lineage

from src.ingestion.cars import load_cars
from src.ingestion.exchange_rates import load_exchange_rates

from src.processing.dictionaries import init_dictionaries
from src.processing.cars import process_cars
from src.processing.exchange_rates import process_exchange_rates
from src.processing.features import build_gold_features
from src.processing.aggregates import build_market_aggregates

from src.quality.checks import (
    run_quality_checks,
    run_gold_quality_checks
)


logger = get_logger(__name__)


def main() -> int:

    setup_logging()

    config = load_config()

    logger.info(
        "Starting %s v%s",
        config["project"]["name"],
        config["project"]["version"]
    )

    init_database()

    run_id = start_etl_run()

    logger.info("ETL run ID: %d", run_id)

    results = {}
    errors = []

    sources = {
        "cars": load_cars,
        "exchange_rates": load_exchange_rates
    }

    status = "success"

    try:

        # DATA LINEAGE

        logger.info("===== DATA LINEAGE STAGE =====")

        results["lineage"] = register_data_lineage()

        # BRONZE

        logger.info("===== BRONZE STAGE =====")

        for source_name, load_function in sources.items():

            try:

                results[source_name] = load_function(
                    run_id
                )

            except Exception as error:

                results[source_name] = {
                    "status": "failed"
                }

                errors.append(
                    f"{source_name}: {error}"
                )

                logger.exception(
                    "Source %s failed",
                    source_name
                )

        failed_count = sum(
            results[source_name]["status"] == "failed"
            for source_name in sources
        )

        if failed_count == len(sources):

            status = "failed"

        elif failed_count > 0:

            status = "partial"

        # SILVER

        if status == "success":

            logger.info("===== SILVER STAGE =====")

            init_dictionaries()

            results["silver_cars"] = process_cars()

            results["silver_exchange_rates"] = (
                process_exchange_rates()
            )

        else:

            logger.warning(
                "Silver stage skipped due to source failures"
            )

        # SILVER QUALITY

        if status == "success":

            logger.info("===== SILVER QUALITY STAGE =====")

            quality_stats = run_quality_checks(run_id)

            results["quality"] = quality_stats

            if quality_stats["failed"] > 0:

                status = "failed"

                errors.append(
                    "Critical data quality violations: "
                    f"{quality_stats['failed']}"
                )

                logger.error(
                    "Pipeline stopped due to critical "
                    "data quality violations"
                )

            elif quality_stats["warning"] > 0:

                logger.warning(
                    "Data quality warnings: %d",
                    quality_stats["warning"]
                )

        # GOLD

        if status == "success":

            logger.info("===== GOLD STAGE =====")

            results["gold_features"] = (
                build_gold_features()
            )

            results["gold_aggregates"] = (
                build_market_aggregates()
            )

        # GOLD QUALITY

        if status == "success":

            logger.info("===== GOLD QUALITY STAGE =====")

            gold_quality_stats = run_gold_quality_checks(
                run_id
            )

            results["gold_quality"] = gold_quality_stats

            if gold_quality_stats["failed"] > 0:

                status = "failed"

                errors.append(
                    "Critical Gold data quality violations: "
                    f"{gold_quality_stats['failed']}"
                )

                logger.error(
                    "Pipeline stopped due to Gold "
                    "quality violations"
                )

            elif gold_quality_stats["warning"] > 0:

                logger.warning(
                    "Gold data quality warnings: %d",
                    gold_quality_stats["warning"]
                )

        logger.info(
            "Starting forecasting stage"
        )

        forecasting_stats = train_models(run_id)

        logger.info(
            "Forecasting completed: "
            "models=%d, predictions=%d, best_model=%s",

            forecasting_stats["models_trained"],
            forecasting_stats["predictions_saved"],
            forecasting_stats["best_model_by_mae"]
        )

    except Exception as error:

        status = "failed"

        errors.append(str(error))

        logger.exception("Pipeline failed")

    finish_etl_run(
        run_id,
        status=status,
        error_message="; ".join(errors) if errors else None
    )

    logger.info("===== PIPELINE SUMMARY =====")

    for stage_name, result in results.items():

        logger.info(
            "%s: %s",
            stage_name,
            result
        )

    logger.info("Pipeline finished: %s", status)

    return {
        "success": 0,
        "partial": 2,
        "failed": 1
    }[status]


if __name__ == "__main__":

    raise SystemExit(main())
