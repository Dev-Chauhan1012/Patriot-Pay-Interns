"""Simple, clean database connection helper.

Reads connection settings directly from .env file or environment variables.
Provides:
- connect(): Connects to PostgreSQL
- execute(sql, params): Runs a single SQL command (e.g. SQL JOIN)
- execute_many(sql, param_list): Runs one bulk SQL command for many rows (No row-by-row loops!)
- fetch_all(sql, params): Reads rows as clean Python dictionaries
- close(): Closes the connection
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union
import psycopg2
from psycopg2.extras import RealDictCursor, execute_batch, execute_values


def _load_env_file() -> None:
    env_path = Path(__file__).resolve().parent / ".env"
    if env_path.exists():
        with env_path.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    key = key.strip()
                    value = value.strip().strip("'\"")
                    if key not in os.environ:
                        os.environ[key] = value


_load_env_file()


class Database:
    """Simple wrapper around psycopg2."""

    def __init__(self, connection_url: Optional[str] = None) -> None:
        if connection_url:
            self.connection_url: str = connection_url
        elif os.environ.get("DATABASE_URL"):
            self.connection_url = os.environ["DATABASE_URL"]
        else:
            host = os.environ.get("DATABASE_HOST", "localhost")
            port = os.environ.get("DATABASE_PORT", "5432")
            user = os.environ.get("DATABASE_USER", "postgres")
            password = os.environ.get("DATABASE_PASSWORD", "admin")
            dbname = os.environ.get("DATABASE_NAME", "uatlive_local_test")
            sslmode = os.environ.get("DATABASE_SSLMODE", "require")
            self.connection_url = (
                f"postgresql://{user}:{password}@{host}:{port}/{dbname}?sslmode={sslmode}"
            )

        self.conn = psycopg2.connect(self.connection_url)
        self.schema: str = "public"

    def execute(self, sql: str, params: Optional[Union[Sequence[Any], Dict[str, Any]]] = None) -> None:
        """Run a single SQL statement (e.g. an SQL JOIN update)."""
        cursor = self.conn.cursor()
        try:
            cursor.execute(sql, params)
        finally:
            cursor.close()

    def execute_many(
        self, 
        sql: str, 
        param_list: Sequence[Sequence[Any]], 
        page_size: int = 500
    ) -> None:
        """Run bulk SQL updates batched across the network in efficient multi-statement pages."""
        if not param_list:
            return
        cursor = self.conn.cursor()
        try:
            execute_batch(cursor, sql, param_list, page_size=page_size)
        finally:
            cursor.close()

    def execute_values(
        self, 
        sql: str, 
        param_list: Sequence[Sequence[Any]], 
        page_size: int = 1000,
        fetch: bool = False
    ) -> Any:
        """Run a query using inline (VALUES %s) without creating temporary tables."""
        if not param_list:
            return [] if fetch else None
        cursor = self.conn.cursor(cursor_factory=RealDictCursor if fetch else None)
        try:
            results = execute_values(cursor, sql, param_list, page_size=page_size, fetch=fetch)
            return results if fetch else None
        finally:
            cursor.close()

    def commit(self) -> None:
        """Commit the active transaction to persist all changes permanently."""
        if self.conn and not self.conn.closed:
            self.conn.commit()

    def rollback(self) -> None:
        """Rollback the active transaction, reverting all uncommitted changes cleanly."""
        if self.conn and not self.conn.closed:
            self.conn.rollback()

    def fetch_all(
        self, 
        sql: str, 
        params: Optional[Union[Sequence[Any], Dict[str, Any]]] = None
    ) -> List[Dict[str, Any]]:
        """Run a SELECT query and return rows as regular Python dictionaries."""
        cursor = self.conn.cursor(cursor_factory=RealDictCursor)
        try:
            cursor.execute(sql, params)
            return [dict(row) for row in cursor.fetchall()]
        finally:
            cursor.close()

    def close(self) -> None:
        """Close database connection."""
        if self.conn and not self.conn.closed:
            self.conn.close()
