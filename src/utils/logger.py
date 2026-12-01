import logging
from logging.handlers import RotatingFileHandler
from src.utils.config import load_config, get_path


def setup_logging() -> None:
    """Configure project logging."""

    config = load_config()
    log_config = config["logging"]

    # Create log directory
    log_dir = get_path(config["paths"]["logs"])
    log_dir.mkdir(parents=True, exist_ok=True)

    log_path = log_dir / log_config["filename"]

    # Logging level
    level = getattr(
        logging,
        log_config["level"].upper()
    )

    # Message format
    formatter = logging.Formatter(
        log_config["format"]
    )

    # File handler
    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=log_config["max_bytes"],
        backupCount=log_config["backup_count"],
        encoding=log_config["encoding"]
    )
    file_handler.setFormatter(formatter)

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    # Root logger configuration
    logging.basicConfig(
        level=level,
        handlers=[file_handler, console_handler],
        force=True
    )


def get_logger(name: str) -> logging.Logger:
    """Return a logger for a specific module."""

    return logging.getLogger(name)
