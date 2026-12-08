"""Isolated operator-command and exact-key helper behavior."""

import asyncio
import json
from argparse import Namespace
from pathlib import Path
from uuid import uuid4

import pytest

from backend.cli import order_retention as cli
from backend.services import order_retention_unlink as unlink
from backend.services.order_retention_service import RetentionSummary


class _Result:
    def __init__(self, value):
        self.value = value

    def scalar_one(self):
        return self.value


class _Connection:
    def __init__(self, acquired=True):
        self.acquired = acquired
        self.statements = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None

    async def execute(self, statement, *_args):
        self.statements.append(str(statement))
        return _Result(self.acquired)

    async def commit(self):
        return None


class _Engine:
    def __init__(self, acquired=True):
        self.lock = _Connection(acquired)
        self.work = _Connection()
        self.connections = [self.lock, self.work]
        self._cursor = 0

    def connect(self):
        connection = self.connections[self._cursor]
        self._cursor += 1
        return connection


class _Session:
    def __init__(self, **_kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None


def _args(mode, **kwargs):
    return Namespace(mode=mode, tenant_id=kwargs.get("tenant_id"),
                     orders=kwargs.get("orders", 25), keys=kwargs.get("keys", 100),
                     backfill_limit=kwargs.get("backfill_limit", 500))


def _wire(monkeypatch, acquired=True):
    engine = _Engine(acquired)
    monkeypatch.setattr(cli, "get_engine", lambda: engine)
    monkeypatch.setattr(cli, "AsyncSession", _Session)
    return engine


def test_preview_is_read_only_and_does_not_take_run_lock(monkeypatch):
    engine = _wire(monkeypatch)
    async def preview(_db, *, tenant_id):
        assert tenant_id is None
        return RetentionSummary(mode="preview", eligible=3)
    monkeypatch.setattr(cli, "preview_retention", preview)
    result = asyncio.run(cli._run(_args("preview")))
    assert result.eligible == 3
    assert not any("advisory" in sql for sql in engine.lock.statements)


def test_backfill_takes_and_releases_global_lock(monkeypatch):
    engine = _wire(monkeypatch)
    async def backfill(_db, *, limit):
        assert limit == 2
        return RetentionSummary(mode="backfill", examined=2)
    monkeypatch.setattr(cli, "backfill_due_times", backfill)
    result = asyncio.run(cli._run(_args("backfill", backfill_limit=2)))
    assert result.examined == 2
    assert any("pg_try_advisory_lock" in sql for sql in engine.lock.statements)
    assert any("pg_advisory_unlock" in sql for sql in engine.lock.statements)


def test_overlapping_backfill_is_rejected(monkeypatch):
    _wire(monkeypatch, acquired=False)
    with pytest.raises(RuntimeError, match="already_running"):
        asyncio.run(cli._run(_args("backfill")))


def test_apply_is_bounded_and_scoped_to_pilot(monkeypatch):
    _wire(monkeypatch)
    tenant = uuid4()
    deletion = uuid4()
    monkeypatch.setenv("ORDER_RETENTION_APPLY_ENABLED", "true")
    monkeypatch.setenv("ORDER_RETENTION_TENANT_ALLOWLIST", str(tenant))
    monkeypatch.setattr(cli, "_volume_config", lambda: (Path("current"), Path("legacy"), "marker"))
    calls = []
    async def purge(_db, *, limit, tenant_id):
        calls.append(("purge", limit, tenant_id))
        return RetentionSummary(mode="apply", cleaned=1)
    async def claim(_db, *, limit, tenant_id):
        calls.append(("claim", limit, tenant_id))
        return [deletion] if len([call for call in calls if call[0] == "claim"]) == 1 else []
    async def process(_db, deletion_id, **kwargs):
        calls.append(("process", deletion_id, kwargs["marker"]))
        return "done"
    async def depth(_db):
        return 0, None
    monkeypatch.setattr(cli, "purge_due_orders", purge)
    monkeypatch.setattr(cli, "claim_deletions", claim)
    monkeypatch.setattr(cli, "process_claim", process)
    monkeypatch.setattr(cli, "queue_depth", depth)
    result = asyncio.run(cli._run(_args("apply", tenant_id=tenant, orders=1, keys=1)))
    assert result.cleaned == 1
    assert calls == [("purge", 1, tenant), ("claim", 1, tenant),
                     ("process", deletion, "marker")]


@pytest.mark.parametrize("mode,budget", [("apply", 201), ("backfill", 501)])
def test_budget_hard_caps_reject_before_database(monkeypatch, mode, budget):
    monkeypatch.setenv("ORDER_RETENTION_APPLY_ENABLED", "true")
    monkeypatch.setattr(cli, "_volume_config", lambda: (Path("current"), Path("legacy"), "marker"))
    args = _args(mode, orders=budget, backfill_limit=budget)
    with pytest.raises(RuntimeError, match="invalid_budget"):
        asyncio.run(cli._run(args))


def test_cli_emits_only_aggregate_summary_and_failure_code(monkeypatch, capsys):
    monkeypatch.setattr(cli, "_arguments", lambda: _args("preview"))
    async def preview(_args):
        return RetentionSummary(mode="preview", eligible=2)
    monkeypatch.setattr(cli, "_run", preview)
    assert cli.main() == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["eligible"] == 2 and payload["exit_status"] == 0
    async def failed(_args):
        raise RuntimeError("apply_disabled")
    monkeypatch.setattr(cli, "_run", failed)
    assert cli.main() == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["error_code"] == "apply_disabled" and payload["exit_status"] == 1


def test_unlink_helper_main_and_marker_errors(tmp_path, monkeypatch, capsys):
    root = tmp_path / "current"
    legacy = tmp_path / "legacy"
    for directory in (root, legacy):
        directory.mkdir()
        (directory / unlink.MARKER).write_text("marker")
    key = "a" * 32 + ".obj"
    monkeypatch.setattr(unlink.sys, "argv", ["helper"])
    assert unlink.main() == 2
    monkeypatch.setattr(unlink.sys, "argv", ["helper", str(root), key, "marker", str(legacy)])
    assert unlink.main() == 0
    assert capsys.readouterr().out.strip() == "absent"
    (legacy / unlink.MARKER).write_text("wrong")
    assert unlink.main() == 1
    assert "invalid_volume" in capsys.readouterr().err
