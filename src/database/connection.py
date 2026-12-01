import sqlite3
from contextlib import contextmanager
from src.utils.config import load_config, get_path


def get_connection() -> sqlite3.Connection:
    """Create a connection to the SQLite database."""

    config = load_config()

    db_path = get_path(config["paths"]["database"])
    db_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        db_path,
        timeout=30
    )

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA busy_timeout = 30000")

    return connection


@contextmanager
def database_session():
    """Manage database transactions and connections."""

    connection = get_connection()

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
