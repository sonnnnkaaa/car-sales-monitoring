from src.utils.config import load_config
from src.utils.logger import setup_logging, get_logger
from src.database.init_db import init_database
from src.database.metadata import (
    start_etl_run,
    finish_etl_run
)
from src.ingestion.cars import load_cars


logger = get_logger(__name__)


def main():
    setup_logging()

    config = load_config()

    logger.info(
        "Starting %s v%s",
        config["project"]["name"],
        config["project"]["version"]
    )

    run_id = None

    try:
        init_database()

        run_id = start_etl_run()

        logger.info(
            "ETL run ID: %d",
            run_id
        )

        # Bronze layer
        cars_result = load_cars(run_id)

        logger.info(
            "Cars load result: %s",
            cars_result
        )

        finish_etl_run(
            run_id,
            status="success"
        )

        logger.info(
            "Pipeline finished successfully"
        )

    except Exception as error:
        logger.exception("Pipeline failed")

        if run_id is not None:
            finish_etl_run(
                run_id,
                status="failed",
                error_message=str(error)
            )

        raise


if __name__ == "__main__":
    main()
