import time
from src.utils.logger import get_logger


logger = get_logger(__name__)


def execute_with_retry(
    operation,
    max_retries: int,
    retry_delay: int
):
    """Execute an operation with retry attempts."""

    if max_retries < 1:
        raise ValueError("max_retries must be at least 1")

    for attempt in range(1, max_retries + 1):
        try:
            return operation()

        except Exception as error:
            logger.warning(
                "Attempt %d/%d failed: %s",
                attempt,
                max_retries,
                error
            )

            if attempt == max_retries:
                raise

            time.sleep(retry_delay)
