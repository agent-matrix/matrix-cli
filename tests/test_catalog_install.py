"""`matrix install` / `matrix run` for real catalog ids (no network, no Hub write).

conftest.py replaces matrix_sdk with a stub for the whole suite; these tests
use the installed SDK, so a mismatch between the two packages shows up here.
"""
import json
import sys

import pytest
from typer.testing import CliRunner

from matrix_cli.commands import install, mcp, resolution, run
from matrix_cli.util.mcp_transport import is_sse_url

STDIO = "mcp.io-github-Sidd27-infrawise.stdio.3fcbb1c975@0.12.3"
REMOTE = "mcp.site-inxassets-commerce-agent.sse.7c7880e44e@2.5.1"
MANIFESTS = {
    STDIO: {"mcp_registration": {"server": {"exec": {"cmd": ["npx", "infrawise@0.12.3"]}}},
            "packages": [{"identifier": "infrawise", "environmentVariables": [{"name": "KEY", "isRequired": True}]}]},
    REMOTE: {"mcp_registration": {"server": {"transport": "SSE", "url": "https://x.test/commerce/mcp"}}},
}


@pytest.fixture
def cli(monkeypatch, tmp_path):
    for name in [n for n in sys.modules if n == "matrix_sdk" or n.startswith("matrix_sdk.")]:
        monkeypatch.delitem(sys.modules, name)
    from matrix_sdk import alias, catalog, runtime

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("MATRIX_HOME", str(tmp_path / "m"))
    monkeypatch.setattr(runtime, "STATE_DIR", tmp_path / "m" / "state")
    monkeypatch.setattr(runtime, "LOGS_DIR", tmp_path / "m" / "logs")
    monkeypatch.setattr(catalog, "fetch_manifest", lambda uid, **k: MANIFESTS[uid])
    db = {}
    monkeypatch.setattr(alias, "AliasStore", lambda *a, **k: type("S", (), {
        "get": lambda s, n: db.get(n), "set": lambda s, n, **v: db.__setitem__(n, v)})())

    class NoHubWrite:
        def install(self, *a, **k):
            raise AssertionError("catalog installs must not POST to the Hub")

    monkeypatch.setattr(install, "client_from_config", lambda cfg: NoHubWrite())
    yield lambda app, *args: CliRunner().invoke(app, list(args))
    for name in [n for n in sys.modules if n == "matrix_sdk" or n.startswith("matrix_sdk.")]:
        del sys.modules[name]   # monkeypatch then restores the stub


def test_mixed_case_ids_are_catalog_ids():
    assert resolution._is_catalog_uid(STDIO)


def test_stdio_entry_prints_the_client_configuration(cli):
    res = cli(install.app, STDIO, "--alias", "iw", "--no-prompt")
    assert res.exit_code == 0, res.output
    config = json.loads(res.output[res.output.index("{"):res.output.rindex("}") + 1])
    assert config == {"mcpServers": {"iw": {"command": "npx", "args": ["infrawise@0.12.3"], "env": {"KEY": "<KEY>"}}}}
    assert "matrix run" not in res.output
    started = cli(run.app, "iw")
    assert started.exit_code == 2 and "MCP client starts it" in started.output


def test_remote_entry_connects_with_the_published_url(cli):
    assert cli(install.app, REMOTE, "--alias", "inx", "--no-prompt").exit_code == 0
    res = cli(run.app, "inx")
    assert res.exit_code == 0, res.output
    assert "https://x.test/commerce/mcp" in res.output and "/sse" not in res.output and "/health" not in res.output
    url, _ = mcp._final_url_from_inputs(url=None, alias="inx", port=None, endpoint=mcp.DEFAULT_ENDPOINT, matrix_home=None)
    assert url == "https://x.test/commerce/mcp"


def test_unparseable_id_is_an_error_not_a_traceback(cli, monkeypatch):
    monkeypatch.setattr(install, "resolve_fqid", lambda *a, **k: type("R", (), {"fqid": "???", "note": None})())
    res = cli(install.app, "???", "--no-prompt")
    assert res.exit_code == 10 and "Install failed" in res.output


def test_transport_choice():
    assert is_sse_url("http://127.0.0.1:7000/sse/") and is_sse_url("http://h/messages/")
    assert not is_sse_url("https://x.test/mcp") and not is_sse_url("https://x.test/sse/mcp")
