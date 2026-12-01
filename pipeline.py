from src.utils.config import load_config
from src.utils.logger import setup_logging, get_logger
from src.database.init_db import init_database


logger = get_logger(__name__)


def main():
    setup_logging()

    config = load_config()

    logger.info(
        "Starting %s v%s",
        config["project"]["name"],
        config["project"]["version"]
    )

    try:
        init_database()

        logger.info("Pipeline finished successfully")

    except Exception:
        logger.exception("Pipeline failed")
        raise


if __name__ == "__main__":
    main()
