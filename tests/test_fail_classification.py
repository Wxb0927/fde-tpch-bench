"""Error classification must map failures to the fixed vocabulary.

No live database: we construct the same exception classes psycopg2 raises.
pgcode is set by the driver at raise time and is read-only on manually
constructed instances — the message-based paths are tested directly, and
the pgcode path is tested with a property mock.
"""
from __future__ import annotations

from unittest.mock import PropertyMock, patch

import psycopg2
import psycopg2.errors

from src.db import classify_exception

ALLOWED = {"connection", "timeout", "syntax", "other"}


def test_connection_refused_is_connection():
    exc = psycopg2.OperationalError(
        'connection to server at "127.0.0.1", port 1 failed: Connection refused'
    )
    cls, msg = classify_exception(exc)
    assert cls == "connection"
    assert "Connection refused" in msg or "127.0.0.1" in msg


def test_pg_hba_rejection_is_connection():
    exc = psycopg2.OperationalError(
        'connection to server at "127.0.0.1", port 5434 failed: '
        'FATAL:  no pg_hba.conf entry for host "172.22.0.1"'
    )
    cls, _ = classify_exception(exc)
    assert cls == "connection"


def test_syntax_error_by_message_is_syntax():
    # no pgcode (manually constructed) — message path
    exc = psycopg2.ProgrammingError('syntax error at or near "(" LINE 1: select (')
    cls, _ = classify_exception(exc)
    assert cls == "syntax"


def test_syntax_error_by_pgcode_is_syntax():
    # driver-set SQLSTATE 42601, message without the words "syntax error"
    exc = psycopg2.ProgrammingError('something odd at token 1')
    with patch.object(type(exc), "pgcode", new_callable=PropertyMock) as p:
        p.return_value = "42601"
        cls, _ = classify_exception(exc)
    assert cls == "syntax"


def test_undefined_table_by_pgcode_is_syntax():
    exc = psycopg2.ProgrammingError('relation "nope" does not exist')
    with patch.object(type(exc), "pgcode", new_callable=PropertyMock) as p:
        p.return_value = "42P01"
        cls, _ = classify_exception(exc)
    assert cls == "syntax"


def test_statement_timeout_is_timeout():
    # QueryCanceled -> OperationalError; message contains "timeout"
    exc = psycopg2.errors.QueryCanceled(
        "canceling statement due to statement timeout"
    )
    cls, _ = classify_exception(exc)
    assert cls == "timeout"


def test_unknown_is_other():
    exc = RuntimeError("something weird")
    cls, _ = classify_exception(exc)
    assert cls == "other"


def test_programming_error_without_syntax_is_other():
    # e.g. wrong column type at runtime, no sqlstate in manual construction
    exc = psycopg2.ProgrammingError('column "xyz" does not exist')
    cls, _ = classify_exception(exc)
    assert cls == "other"


def test_classification_covers_all_vocabulary():
    samples = [
        psycopg2.OperationalError("refused"),
        psycopg2.ProgrammingError("syntax error"),
        psycopg2.errors.QueryCanceled("timeout"),
        ValueError("other"),
    ]
    for e in samples:
        cls, _ = classify_exception(e)
        assert cls in ALLOWED, f"{type(e).__name__} -> {cls} not in {ALLOWED}"
