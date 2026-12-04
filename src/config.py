"""Config loading and validation.

Fail-fast with readable errors: rounds=0, empty sql_dir, concurrency=0 and
missing targets are rejected here — never silently defaulted downstream.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml


class ConfigError(ValueError):
    """Raised when the config file is invalid. Message is user-facing."""


@dataclass(frozen=True)
class Target:
    name: str
    dsn: str


@dataclass(frozen=True)
class Config:
    sql_dir: Path
    output_dir: Path
    warmup_rounds: int
    rounds: int
    concurrency: int
    fail_fast: bool
    timeout_seconds: float
    targets: tuple[Target, ...] = ()


_DSN_RE = re.compile(r"\bhost=\S+.*\buser=\S+.*\bdbname=\S+", re.S)


def load_config(path: str | Path) -> Config:
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"config file not found: {path}")

    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise ConfigError(f"config is not valid YAML: {e}") from e

    if not isinstance(raw, dict):
        raise ConfigError("config root must be a mapping (key: value)")

    errors: list[str] = []

    # --- rounds / concurrency ---
    # NOTE: bool is a subclass of int in Python — reject it explicitly.
    def _is_int(v) -> bool:
        return isinstance(v, int) and not isinstance(v, bool)

    rounds = raw.get("rounds")
    if not _is_int(rounds) or rounds < 1:
        errors.append(f"rounds must be an integer >= 1, got {rounds!r}")

    warmup = raw.get("warmup_rounds", 0)
    if not _is_int(warmup) or warmup < 0:
        errors.append(f"warmup_rounds must be an integer >= 0, got {warmup!r}")

    concurrency = raw.get("concurrency")
    if not _is_int(concurrency) or concurrency < 1:
        errors.append(f"concurrency must be an integer >= 1, got {concurrency!r}")

    timeout = raw.get("timeout_seconds", 60)
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
        errors.append(f"timeout_seconds must be a number > 0, got {timeout!r}")

    fail_fast = raw.get("fail_fast", False)
    if not isinstance(fail_fast, bool):
        errors.append(f"fail_fast must be true/false, got {fail_fast!r}")

    # --- sql_dir: must exist AND contain at least one .sql ---
    sql_dir_raw = raw.get("sql_dir")
    if not sql_dir_raw:
        errors.append("sql_dir is required")
        sql_dir: Path | None = None
    else:
        sql_dir = Path(str(sql_dir_raw))
        if not sql_dir.is_dir():
            errors.append(f"sql_dir does not exist or is not a directory: {sql_dir}")
        elif not any(sql_dir.glob("*.sql")):
            errors.append(f"sql_dir contains no .sql files: {sql_dir}")

    output_dir_raw = raw.get("output_dir", "results")
    output_dir = Path(str(output_dir_raw))

    # --- targets ---
    targets_raw = raw.get("targets")
    targets: list[Target] = []
    if not isinstance(targets_raw, list) or not targets_raw:
        errors.append("targets must be a non-empty list of {name, dsn}")
    else:
        seen: set[str] = set()
        for i, t in enumerate(targets_raw):
            if not isinstance(t, dict):
                errors.append(f"targets[{i}] must be a mapping with name and dsn")
                continue
            name = t.get("name")
            dsn = t.get("dsn")
            if not name or not isinstance(name, str):
                errors.append(f"targets[{i}].name is required")
            elif name in seen:
                errors.append(f"targets[{i}].name duplicate: {name!r}")
            else:
                seen.add(name)
            if not dsn or not isinstance(dsn, str):
                errors.append(f"targets[{i}].dsn is required")
            elif not all(k in dsn for k in ("host=", "user=", "dbname=")):
                errors.append(
                    f"targets[{i}].dsn must contain host=, user=, dbname= "
                    f"(libpq key=value form), got {dsn!r}"
                )
            if name and dsn and all(k in dsn for k in ("host=", "user=", "dbname=")):
                targets.append(Target(name=str(name), dsn=str(dsn)))

    if errors:
        raise ConfigError("invalid config:\n  - " + "\n  - ".join(errors))

    assert sql_dir is not None and targets
    return Config(
        sql_dir=sql_dir,
        output_dir=output_dir,
        warmup_rounds=warmup,
        rounds=rounds,
        concurrency=concurrency,
        fail_fast=fail_fast,
        timeout_seconds=float(timeout),
        targets=tuple(targets),
    )
