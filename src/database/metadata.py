from datetime import datetime, timezone
from src.database.connection import database_session


def utc_now() -> str:
    """Return current UTC timestamp."""

    return datetime.now(timezone.utc).isoformat()


def start_etl_run() -> int:
    """Register a new ETL run."""

    with database_session() as connection:
        cursor = connection.execute("""
            INSERT INTO etl_runs (
                started_at,
                status
            )
            VALUES (?, 'running')
        """, (utc_now(),))

        return cursor.lastrowid


def finish_etl_run(
    run_id: int,
    status: str,
    error_message: str | None = None
) -> None:
    """Update ETL run status."""

    with database_session() as connection:
        connection.execute("""
            UPDATE etl_runs
            SET finished_at = ?,
                status = ?,
                error_message = ?
            WHERE run_id = ?
        """, (
            utc_now(),
            status,
            error_message,
            run_id
        ))


def start_load_run(
    run_id: int,
    source_name: str
) -> int:
    """Register a new source load."""

    with database_session() as connection:
        cursor = connection.execute("""
            INSERT INTO load_runs (
                run_id,
                source_name,
                started_at,
                status
            )
            VALUES (?, ?, ?, 'running')
        """, (
            run_id,
            source_name,
            utc_now()
        ))

        return cursor.lastrowid


def finish_load_run(
    load_id: int,
    status: str,
    rows_received: int = 0,
    rows_inserted: int = 0,
    rows_updated: int = 0,
    rows_skipped: int = 0,
    source_version: str | None = None,
    error_message: str | None = None,
    connection=None
) -> None:
    """Update source load statistics."""

    query = """
        UPDATE load_runs
        SET finished_at = ?,
            status = ?,
            rows_received = ?,
            rows_inserted = ?,
            rows_updated = ?,
            rows_skipped = ?,
            source_version = ?,
            error_message = ?
        WHERE load_id = ?
    """

    params = (
        utc_now(),
        status,
        rows_received,
        rows_inserted,
        rows_updated,
        rows_skipped,
        source_version,
        error_message,
        load_id
    )

    if connection is not None:
        connection.execute(query, params)
    else:
        with database_session() as connection:
            connection.execute(query, params)


def is_version_loaded(
    source_name: str,
    source_version: str
) -> bool:
    """Check whether a source version was loaded."""

    with database_session() as connection:
        result = connection.execute("""
            SELECT 1
            FROM load_runs
            WHERE source_name = ?
              AND source_version = ?
              AND status = 'success'
            LIMIT 1
        """, (
            source_name,
            source_version
        )).fetchone()

    return result is not None

