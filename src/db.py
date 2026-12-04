"""Database access and error classification.

error_class vocabulary (fixed, used by report and tests):
  connection — cannot reach server / auth / db missing
  timeout    — statement exceeded timeout_seconds
  syntax     — SQL rejected by the server (parse/semantic error)
  other      — anything else
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

import psycopg2
import psycopg2.extensions
import psycopg2.errors

_ERROR_CLASS_OTHER = "other"


@dataclass(frozen=True)
class QueryOutcome:
    success: bool
    error_class: str | None  # None on success
    error_message: str | None  # None on success
    row_count: int | None


def classify_exception(exc: BaseException) -> tuple[str, str]:
    """Map a driver/OS exception to (error_class, message)."""
    msg = f"{type(exc).__name__}: {exc}".strip()
    # connection problems
    if isinstance(exc, psycopg2.OperationalError):
        low = str(exc).lower()
        if "timeout" in low or "timed out" in low:
            return "timeout", msg
        return "connection", msg
    if isinstance(exc, (psycopg2.InterfaceError, psycopg2.DatabaseError)) and not isinstance(
        exc, (psycopg2.ProgrammingError, psycopg2.DataError, psycopg2.IntegrityError)
    ):
        # DatabaseError that is not a SQL error often means connection dropped
        low = str(exc).lower()
        if "connection" in low or "closed" in low:
            return "connection", msg
    # SQL errors
    if isinstance(
        exc,
        (
            psycopg2.ProgrammingError,
            psycopg2.SyntaxError if hasattr(psycopg2, "SyntaxError") else psycopg2.ProgrammingError,
        ),
    ):
        # ProgrammingError covers syntax + undefined table; server SQLSTATE is decisive
        sqlstate = getattr(exc, "pgcode", None)
        if sqlstate and sqlstate.startswith(("42", "26")):  # syntax / undefined object
            return "syntax", msg
        if "syntax error" in str(exc).lower():
            return "syntax", msg
        return _ERROR_CLASS_OTHER, msg
    if isinstance(exc, psycopg2.DataError):
        return _ERROR_CLASS_OTHER, msg
    # async timeout from asyncio would land here; psycopg2 uses statement_timeout
    if "timeout" in msg.lower() or "timed out" in msg.lower():
        return "timeout", msg
    return _ERROR_CLASS_OTHER, msg


def run_query(dsn: str, sql: str, timeout_seconds: float) -> QueryOutcome:
    """Execute one SQL statement against dsn; classify any failure.

    Phase split matters for fail_fast: ANY failure while establishing the
    connection (including connect-timeout) is `connection`, never `timeout`.
    `timeout` is reserved for statement_timeout after the session is up.
    """
    # --- phase 1: connect (all errors here => connection) ---
    try:
        conn = psycopg2.connect(dsn, connect_timeout=max(5, int(timeout_seconds)))
    except (KeyboardInterrupt, SystemExit):
        raise
    except BaseException as e:  # noqa: BLE001
        return QueryOutcome(False, "connection", f"{type(e).__name__}: {e}".strip(), None)

    # --- phase 2: execute ---
    try:
        conn.autocommit = True  # each query independent; no txn state leakage
        with conn.cursor() as cur:
            # statement_timeout is in milliseconds
            cur.execute("SET statement_timeout = %s", (int(timeout_seconds * 1000),))
            cur.execute(sql)
            if cur.description is not None:
                rows = cur.fetchall()
                return QueryOutcome(True, None, None, len(rows))
            return QueryOutcome(True, None, None, cur.rowcount if cur.rowcount >= 0 else 0)
    except (KeyboardInterrupt, SystemExit):
        raise  # Ctrl+C must not become a query failure row
    except BaseException as e:  # noqa: BLE001 — classification is the point
        cls, msg = classify_exception(e)
        return QueryOutcome(False, cls, msg, None)
    finally:
        try:
            conn.close()
        except Exception:
            pass


def load_sql_files(sql_dir: Path) -> list[tuple[str, Path]]:
    """Return sorted (query_id, path) for q*.sql in sql_dir."""
    files = sorted(sql_dir.glob("q*.sql"), key=lambda p: _qnum(p.stem))
    return [(p.stem, p) for p in files]


def _qnum(stem: str) -> int:
    m = re_match(stem)
    return m if m is not None else 10**6


def re_match(stem: str) -> int | None:
    import re

    m = re.fullmatch(r"q(\d+)", stem, re.I)
    return int(m.group(1)) if m else None
