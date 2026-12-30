# SPDX-License-Identifier: Apache-2.0
# tests/test_search_cli.py
from __future__ import annotations

import json
import importlib
from typing import Any, Dict

import pytest
from typer.testing import CliRunner


class FakeMatrixError(Exception):
    def __init__(self, status_code: int, detail: str = "bad"):
        super().__init__(detail)
        self.status_code = status_code


class FakeClient:
    def __init__(self, payload: Dict[str, Any] | Exception):
        self._payload = payload

    def search(self, **params) -> Dict[str, Any]:
        if isinstance(self._payload, Exception):
            raise self._payload
        # Echo the params back so we can assert them in --json mode
        out = dict(self._payload)
        out["__params__"] = params
        return out


def import_search_module():
    """
    Import the CLI search command as a package module so its relative imports resolve:
    matrix_cli.commands.search
    """
    m = importlib.import_module("matrix_cli.commands.search")
    return importlib.reload(m)


def test_cli_prints_table(monkeypatch: pytest.MonkeyPatch):
    mod = import_search_module()

    payload = {
        "items": [
            {
                "id": "tool:hello@0.1.0",
                "type": "tool",
                "name": "hello",
                "version": "0.1.0",
                "summary": "Hello from SDK",
                "score_final": 0.42,
            }
        ],
        "total": 1,
    }
    # Stub SDK client factory
    mod.client_from_config = lambda cfg: FakeClient(payload)  # type: ignore[attr-defined]

    runner = CliRunner()
    result = runner.invoke(
        mod.app, ["Hello", "--type", "tool", "--mode", "keyword", "--limit", "5"]
    )
    assert result.exit_code == 0, result.stdout
    out = result.stdout
    assert "tool:hello@0.1.0" in out
    assert "results" in out.lower()


def test_cli_json_flag_outputs_raw_json(monkeypatch: pytest.MonkeyPatch):
    mod = import_search_module()

    payload = {"items": [], "total": 0}
    mod.client_from_config = lambda cfg: FakeClient(payload)  # type: ignore[attr-defined]

    runner = CliRunner()
    result = runner.invoke(mod.app, ["Nothing", "--json"])
    assert result.exit_code == 0, result.stdout

    data = json.loads(result.stdout)
    assert data["items"] == []
    assert data["total"] == 0
    # New default behavior: pending included by default (even in prod) unless user requests certified-only.
    assert data["__params__"] == {"q": "Nothing", "limit": 5, "include_pending": True}


def test_cli_handles_matrix_error(monkeypatch: pytest.MonkeyPatch):
    """A failed request exits nonzero and is not reported as an empty result."""
    mod = import_search_module()

    err = FakeMatrixError(500, "boom")
    mod.client_from_config = lambda cfg: FakeClient(err)  # type: ignore[attr-defined]

    runner = CliRunner()
    result = runner.invoke(mod.app, ["Hello"])
    assert result.exit_code == 1, result.output
    assert "search failed" in result.output.lower()
    assert "0 results" not in result.output.lower()
    assert "remotes ingest" not in result.output.lower()


DNS = ConnectionError(
    "HTTPSConnectionPool(host='nonexistent-host.invalid', port=443): Max retries exceeded "
    "with url: /catalog/search (Caused by NameResolutionError: [Errno -2] Name or service not known)"
)


@pytest.mark.parametrize("args", [["github mcp"], ["github mcp", "--json"]])
def test_cli_transport_error_exits_2_without_import_tip(monkeypatch: pytest.MonkeyPatch, args):
    mod = import_search_module()
    mod.client_from_config = lambda cfg: FakeClient(DNS)  # type: ignore[attr-defined]
    monkeypatch.setenv("MATRIX_HUB_BASE", "https://nonexistent-host.invalid")

    result = CliRunner().invoke(mod.app, args + ["--retries", "0"])
    out = result.output.lower()
    assert result.exit_code == 2, result.output
    assert "could not reach the matrix hub" in out
    assert "0 results" not in out
    assert "remotes ingest" not in out


def test_cli_valid_empty_search_still_exits_0(monkeypatch: pytest.MonkeyPatch):
    mod = import_search_module()
    mod.client_from_config = lambda cfg: FakeClient({"items": [], "total": 0})  # type: ignore[attr-defined]
    result = CliRunner().invoke(mod.app, ["zzzz-no-such-thing"])
    assert result.exit_code == 0, result.output
    assert "0 results" in result.output.lower()


@pytest.mark.parametrize(
    "args",
    [
        ["Microsoft Learn"],
        ["Microsoft", "Learn"],
        ["Microsoft", "Learn", "--limit", "3"],
        ["--limit", "3", "Microsoft", "Learn"],
        ["Microsoft", "--limit", "3", "Learn"],
    ],
)
def test_search_words_need_no_quotes(monkeypatch, args):
    """Through the real `matrix` command: the words are one query, wherever the options stand."""
    from matrix_cli.__main__ import app

    main = next(c for c in app.registered_commands if c.name == "search").callback
    monkeypatch.setitem(
        main.__globals__, "client_from_config", lambda cfg: FakeClient({"items": []})
    )

    result = CliRunner().invoke(app, ["search", *args, "--json"])
    assert result.exit_code == 0, result.output
    params = json.loads(result.stdout)["__params__"]
    assert params["q"] == "Microsoft Learn"
    assert params["limit"] == (3 if "--limit" in args else 5)


def test_search_without_words_is_still_an_error():
    from matrix_cli.__main__ import app

    assert CliRunner().invoke(app, ["search"]).exit_code == 2
