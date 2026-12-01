from pathlib import Path
from src.database.connection import database_session
from src.utils.logger import get_logger


logger = get_logger(__name__)

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def init_database() -> None:
    """Initialize database schema."""

    logger.info("Initializing database")

    schema = SCHEMA_PATH.read_text(
        encoding="utf-8"
    )

    with database_session() as connection:
        connection.executescript(
            "BEGIN;\n" + schema + "\nCOMMIT;"
        )

        tables = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """).fetchall()

    logger.info(
        "Database initialized: %d tables",
        len(tables)
    )

    for table in tables:
        logger.info("Table: %s", table["name"])
