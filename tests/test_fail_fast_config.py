"""Config rejection tests — fail-fast, readable errors, no silent defaults."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.config import ConfigError, load_config


def _cfg(**overrides) -> str:
    base = {
        "sql_dir": "sql/tpch",
        "output_dir": "results",
        "warmup_rounds": 1,
        "rounds": 3,
        "concurrency": 4,
        "fail_fast": "false",
        "timeout_seconds": 60,
    }
    base.update(overrides)
    lines = [f"{k}: {v}" for k, v in base.items() if k != "targets"]
    lines.append("targets:")
    lines.append('  - name: a')
    lines.append('    dsn: "host=127.0.0.1 user=u dbname=d"')
    return "\n".join(lines) + "\n"


def _write(tmp_path: Path, content: str) -> Path:
    p = tmp_path / "cfg.yaml"
    p.write_text(content, encoding="utf-8")
    return p


def test_valid_config_loads(tmp_path: Path):
    cfg = load_config(_write(tmp_path, _cfg()))
    assert cfg.rounds == 3
    assert cfg.concurrency == 4
    assert cfg.fail_fast is False
    assert len(cfg.targets) == 1
    assert cfg.targets[0].name == "a"


@pytest.mark.parametrize(
    "override,fragment",
    [
        ({"rounds": 0}, "rounds must be an integer >= 1"),
        ({"rounds": -1}, "rounds must be an integer >= 1"),
        ({"concurrency": 0}, "concurrency must be an integer >= 1"),
        ({"warmup_rounds": -1}, "warmup_rounds must be an integer >= 0"),
        ({"timeout_seconds": 0}, "timeout_seconds must be a number > 0"),
        ({"fail_fast": "maybe"}, "fail_fast must be true/false"),
        ({"sql_dir": "does_not_exist"}, "sql_dir does not exist"),
    ],
)
def test_invalid_values_rejected(tmp_path: Path, override: dict, fragment: str):
    with pytest.raises(ConfigError) as ei:
        load_config(_write(tmp_path, _cfg(**override)))
    assert fragment in str(ei.value)


def test_no_targets_rejected(tmp_path: Path):
    content = "\n".join(
        l for l in _cfg().splitlines() if not l.startswith("targets") and not l.startswith("  -")
        and not l.startswith("    dsn")
    ) + "\n"
    with pytest.raises(ConfigError) as ei:
        load_config(_write(tmp_path, content))
    assert "targets must be a non-empty list" in str(ei.value)


def test_bad_dsn_rejected(tmp_path: Path):
    content = _cfg().replace("host=127.0.0.1 user=u dbname=d", "just-a-string")
    with pytest.raises(ConfigError) as ei:
        load_config(_write(tmp_path, content))
    assert "host=, user=, dbname=" in str(ei.value)


def test_empty_sql_dir_rejected(tmp_path: Path):
    empty = tmp_path / "empty_sql"
    empty.mkdir()
    content = _cfg(sql_dir=empty.as_posix())
    with pytest.raises(ConfigError) as ei:
        load_config(_write(tmp_path, content))
    assert "no .sql files" in str(ei.value)


def test_missing_config_file():
    with pytest.raises(ConfigError) as ei:
        load_config("no_such_config.yaml")
    assert "not found" in str(ei.value)


def test_bool_rejected_for_int_fields(tmp_path: Path):
    # bool is subclass of int in Python — YAML `rounds: True` must not pass
    content = _cfg().replace("rounds: 3", "rounds: True")
    with pytest.raises(ConfigError) as ei:
        load_config(_write(tmp_path, content))
    assert "rounds must be an integer" in str(ei.value)
