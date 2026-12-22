"""SQLite connection and migrations."""

from __future__ import annotations

import fcntl
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from fastapi import Request
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from .config import get_settings


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    settings.create_folders()
    engine = create_engine(f"sqlite:///{settings.database_path}", connect_args={"timeout": 15})

    @event.listens_for(engine, "connect")
    def configure(connection, _record) -> None:
        # WAL lets the API read while the worker process writes.
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA synchronous=NORMAL")

    return engine


def migrate() -> None:
    # Migrations are routine at every start: only problems are worth logging.
    logging.getLogger("alembic").setLevel(logging.WARNING)
    from alembic import command
    from alembic.config import Config

    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent / "migrations").replace("%", "%%"))
    # The API and the worker start together and both migrate: an exclusive file lock makes the second one wait,
    # then find the schema already at head, instead of racing to create the same tables.
    lock_path = get_settings().data_dir / "migrate.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            command.upgrade(config, "head")
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


@contextmanager
def session_scope() -> Iterator[Session]:
    """Commit on success, roll back on error."""
    session = sessionmaker(get_engine(), expire_on_commit=False)()
    try:
        yield session
        session.commit()
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()


def get_session(request: Request) -> Iterator[Session]:
    with session_scope() as session:
        if request.method == "GET" or "/analyses/" in request.url.path:
            session.info["layers"] = request.headers.get("x-musiclens-layers", "")
        yield session
