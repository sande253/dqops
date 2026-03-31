from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlmodel import SQLModel, create_engine, Session
from sqlalchemy.engine import Engine

from .config import Config


_engine = None


def get_engine():
    global _engine
    if _engine is None:
        cfg = Config.from_env()
        _engine = create_engine(cfg.DB_URL, echo=False, future=True)
    return _engine


def init_db() -> None:
    engine = get_engine()
    # Deferred import to avoid circulars
    from .models.persist import PersistBase  # noqa: F401
    SQLModel.metadata.create_all(engine)
    _run_light_migrations(engine)


def _run_light_migrations(engine: Engine) -> None:
    """Apply minimal additive migrations for SQLite (add missing columns).
    This keeps backward compatibility for local dev DBs when we add new optional fields.
    """
    try:
        url = str(engine.url)
        if not url.startswith("sqlite"):
            return  # only handle sqlite here
        with engine.connect() as conn:
            def _ensure_cols(table: str, cols: list[str]) -> None:
                existing = {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})").fetchall()}
                for col in cols:
                    if col not in existing:
                        conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {col} TEXT")

            _ensure_cols(
                "resultrun",
                [f"group{i}" for i in range(1, 10)],
            )
            _ensure_cols(
                "incident",
                [f"group{i}" for i in range(1, 10)],
            )
    except Exception:
        # Never fail app start on migration issues; tests may use fresh DB
        pass


@contextmanager
def get_session() -> Iterator[Session]:
    session = Session(get_engine())
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
