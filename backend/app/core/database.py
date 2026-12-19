from contextlib import contextmanager
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from app.core.config import get_settings

_pool: ConnectionPool | None = None


def init_db_pool() -> None:
    global _pool
    if _pool is None:
        settings = get_settings()
        _pool = ConnectionPool(
            conninfo=settings.DATABASE_URL,
            min_size=1,
            max_size=10,
            kwargs={
                "prepare_threshold": None,
                "row_factory": dict_row,
            },
            open=True,
        )


def close_db_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


@contextmanager
def get_db_conn():
    if _pool is None:
        init_db_pool()
    with _pool.connection() as conn:
        yield conn
