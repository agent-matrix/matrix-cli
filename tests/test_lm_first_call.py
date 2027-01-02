"""The local rehearsal must never use a real profile or a registry runner."""

import json
import os
import socket
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

from matrix_cli.__main__ import app
from matrix_cli.commands import first_call as cmd


@pytest.fixture
def home(tmp_path, monkeypatch):
    # Like test_catalog_install, use the installed SDK instead of the global CLI double.
    for name in list(sys.modules):
        if name == "matrix_sdk" or name.startswith("matrix_sdk."):
            monkeypatch.delitem(sys.modules, name)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("MATRIX_HOME", str(tmp_path / "profile"))
    monkeypatch.setattr(
        socket.socket, "connect", Mock(side_effect=AssertionError("network"))
    )
    path = tmp_path / "profile"
    path.mkdir()
    prior = {
        "existing": {"id": "fixture", "target": "keep"},
        "lm-hello": {"target": "real"},
    }
    (path / "aliases.json").write_text(json.dumps(prior))
    (path / "config.json").write_bytes(b"keep")
    (path / "unrelated").write_bytes(b"unchanged")
    before = {p.name: p.read_bytes() for p in path.iterdir()}
    yield tmp_path
    assert {p.name: p.read_bytes() for p in path.iterdir()} == before


@pytest.fixture
def paired(home):
    pytest.importorskip("matrix_sdk.evidence", reason="requires LM-018 candidate")
    return home


def invoke(runner, home, *args):
    result = runner.invoke(
        app, ["first-call", "--checkout", str(home), "--json", *args]
    )
    assert result.exit_code in (0, 2), result.exception
    return json.loads(result.stdout)


@pytest.mark.parametrize(
    ("problem", "expected"),
    [
        ("offline", "catalog_offline"),
        ("bad", "invalid_config"),
        ("two", "ambiguous"),
        ("empty", "missing"),
        ("duplicates", "invalid_config"),
    ],
)
def test_local_diagnostics(problem, expected, runner, home, monkeypatch):
    path = home / "catalog.json"
    if problem == "bad":
        path.write_text("not JSON")
    elif problem == "duplicates":
        path.write_text('{"items":[],"items":[]}')
    elif problem == "two":
        path.write_text(json.dumps({"items": [{"id": cmd.ENTITY}] * 2}))
    elif problem == "empty":
        path.write_text('{"items":[]}')
    spy = Mock(side_effect=AssertionError("no execution"))
    monkeypatch.setattr(cmd.subprocess, "Popen", spy)
    report = invoke(runner, home, "--yes", "--probe", "--registry", str(path))
    assert report["error"] == expected and report["install"] == "not_run"
    assert report["remedy"] == cmd.HELP[expected]
    spy.assert_not_called()


def test_runtime_and_source(paired, runner, monkeypatch):
    monkeypatch.setattr(cmd.shutil, "which", lambda *a, **kw: None)
    assert invoke(runner, paired, "--yes")["error"] == "missing_runtime"
    monkeypatch.setattr(cmd, "_runtime", lambda: None)
    assert invoke(runner, paired, "--yes")["error"] == "source_mismatch"


def test_reject_edited_detail(paired, runner):
    catalog = json.loads(json.dumps(cmd._catalog(None)))
    catalog["detail"][cmd.ENTITY]["evidence"]["release"]["transport"] = "sse"
    path = paired / "catalog.json"
    path.write_text(json.dumps(catalog))
    report = invoke(runner, paired, "--yes", "--registry", str(path))
    assert report["error"] == "wrong_release"
    assert report["install"] == report["probe"] == "not_run"


def test_decline_before_writing(paired, runner, monkeypatch):
    monkeypatch.setattr(cmd, "_runtime", lambda: None)
    monkeypatch.setattr(cmd, "_sources", lambda _: {})
    forbidden = Mock(side_effect=AssertionError("no writes"))
    monkeypatch.setattr(cmd, "TemporaryDirectory", forbidden)
    result = runner.invoke(
        app, ["first-call", "--checkout", str(paired), "--probe"], input="n\n"
    )
    assert result.exit_code == 2 and "untested" in result.stdout
    assert "No files installed" in result.stdout
    assert invoke(runner, paired, "--probe")["error"] == "cancelled"
    forbidden.assert_not_called()


def test_install_is_not_a_pass_and_cleanup_on_failure(paired, runner, monkeypatch):
    monkeypatch.setattr(cmd, "_runtime", lambda: None)
    monkeypatch.setattr(cmd, "_sources", lambda _: {cmd.SERVER: b"not executable"})
    homes = []

    def failed(home, target, report):
        homes.append(home)
        db = json.loads((home / ".matrix/aliases.json").read_text())
        assert db[cmd.ALIAS]["target"] == str(target)
        report["probe"] = "failed"
        raise cmd.Stop("probe_failed")

    monkeypatch.setattr(cmd, "_probe", failed)
    first = invoke(runner, paired, "--yes")
    assert first["install"] == "installed" and first["probe"] == "not_run" and not homes
    result = invoke(runner, paired, "--yes", "--probe")
    assert result["install"] == "installed" and result["probe"] == "failed"
    assert result["uninstall"] == "removed" and not homes[0].exists()


@pytest.mark.skipif(
    not os.getenv("MATRIX_HELLO_ROOT"), reason="requires LM-046 checkout"
)
def test_real_isolated_probe(paired, runner):
    result = invoke(runner, Path(os.environ["MATRIX_HELLO_ROOT"]), "--yes", "--probe")
    assert result["evidence"] == "untested" and not result["publication_eligible"]
    assert result["install"] == "installed" and result["uninstall"] == "removed"
    assert result["probe"] == "passed" and result["calls"] == 1
    assert result["artifact"] == cmd.GREETING
