"""Khởi tạo Engine SQLAlchemy, cấu hình SQLite WAL/busy_timeout và session factory."""

from __future__ import annotations

import sqlite3
from typing import Any

from sqlalchemy import Engine, create_engine, event, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import Base


def create_db_engine(database_url: str) -> Engine:
    """Tạo SQLAlchemy Engine cấu hình an toàn cho truy cập đồng thời trên SQLite."""
    is_sqlite = database_url.startswith("sqlite")
    connect_args: dict[str, Any] = {}
    if is_sqlite:
        connect_args["check_same_thread"] = False
        connect_args["timeout"] = 10.0

    engine = create_engine(
        database_url,
        connect_args=connect_args,
        future=True,
    )

    if is_sqlite:

        @event.listens_for(engine, "connect")
        def _configure_sqlite_connection(dbapi_conn: Any, _connection_record: Any) -> None:
            if isinstance(dbapi_conn, sqlite3.Connection):
                # Tắt autocommit ngầm của pysqlite để kiểm soát rõ BEGIN / BEGIN IMMEDIATE.
                dbapi_conn.isolation_level = None
                cursor = dbapi_conn.cursor()
                try:
                    cursor.execute("PRAGMA foreign_keys=ON")
                    cursor.execute("PRAGMA busy_timeout=10000")
                    cursor.execute("PRAGMA journal_mode=WAL")
                    cursor.execute("PRAGMA synchronous=NORMAL")
                finally:
                    cursor.close()

        @event.listens_for(engine, "begin")
        def _emit_sqlite_begin(conn: Any) -> None:
            if conn.get_execution_options().get("sqlite_begin_immediate"):
                conn.exec_driver_sql("BEGIN IMMEDIATE")
            else:
                conn.exec_driver_sql("BEGIN")

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Tạo factory sinh phiên SQLAlchemy mới cho mỗi yêu cầu hoặc tác vụ nền."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db(engine: Engine) -> None:
    """Tạo toàn bộ bảng cơ sở dữ liệu nếu chưa tồn tại và chạy migration an toàn cho DB cũ."""
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    if "users" in inspector.get_table_names():
        columns = {col["name"] for col in inspector.get_columns("users")}
        if "notification_channel" not in columns:
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "ALTER TABLE users "
                        "ADD COLUMN notification_channel VARCHAR(32)"
                    )
                )
