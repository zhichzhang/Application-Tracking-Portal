from __future__ import annotations

from contextlib import contextmanager
from threading import RLock
from typing import Any, Iterator

from turso_serverless import connect

from config import TURSO_DATABASE_URL, TURSO_AUTH_TOKEN


class SQLiteClient:
    """
    Small Turso/libSQL client with explicit transaction support.
    """

    def __init__(
        self,
        database_url: str,
        auth_token: str,
    ) -> None:
        self.database_url = database_url
        self.auth_token = auth_token

        self._lock = RLock()
        self._in_transaction = False

        self._connection = self._connect()

    def _connect(self):
        connection = connect(
            self.database_url,
            auth_token=self.auth_token,
        )

        connection.execute(
            "PRAGMA foreign_keys = ON"
        )

        connection.commit()

        return connection

    def _reconnect(self) -> None:
        try:
            self._connection.close()
        except Exception:
            pass

        self._connection = self._connect()

    @staticmethod
    def _is_stale_stream_error(
        exc: Exception,
    ) -> bool:
        return (
            "stream not found"
            in str(exc).lower()
        )

    def _execute_once(
        self,
        sql: str,
        parameters: Any = None,
    ):
        if parameters is None:
            return self._connection.execute(
                sql
            )

        return self._connection.execute(
            sql,
            parameters,
        )

    def execute(
        self,
        sql: str,
        parameters: Any = None,
    ):
        """
        Execute one statement.

        Statements outside a transaction are committed immediately.

        A stale stream is retried once only outside a transaction.
        """
        with self._lock:
            try:
                result = self._execute_once(
                    sql,
                    parameters,
                )

                if not self._in_transaction:
                    self._connection.commit()

                return result

            except Exception as exc:
                if (
                    self._in_transaction
                    or not self._is_stale_stream_error(
                        exc
                    )
                ):
                    raise

                self._reconnect()

                result = self._execute_once(
                    sql,
                    parameters,
                )

                self._connection.commit()

                return result

    @contextmanager
    def transaction(
        self,
    ) -> Iterator["SQLiteClient"]:
        """
        Run enclosed repository operations as one transaction.
        """
        with self._lock:
            if self._in_transaction:
                raise RuntimeError(
                    "Nested transactions are not supported."
                )

            try:
                self._execute_once(
                    "BEGIN IMMEDIATE"
                )

                self._in_transaction = True

                yield self

                self._connection.commit()

            except Exception:
                try:
                    self._connection.rollback()
                except Exception:
                    pass

                raise

            finally:
                self._in_transaction = False

    def close(self) -> None:
        with self._lock:
            try:
                self._connection.close()
            except Exception:
                pass


if not TURSO_DATABASE_URL:
    raise RuntimeError(
        "TURSO_DATABASE_URL is not configured."
    )

if not TURSO_AUTH_TOKEN:
    raise RuntimeError(
        "TURSO_AUTH_TOKEN is not configured."
    )


sqlite_client = SQLiteClient(
    database_url=TURSO_DATABASE_URL,
    auth_token=TURSO_AUTH_TOKEN,
)