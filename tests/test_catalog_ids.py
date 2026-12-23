# tests/test_catalog_ids.py
"""Resolve the Hub's real catalog names and ids (docs quickstart example).

Catalog entries are named like 'io.github.github/github-mcp-server' and
have ids like 'mcp.io-github-github-github-mcp-server.stdio.2f31fb334a@0.20.2'.
The resolver used to search for the hyphen slug only (which matches no
name) and treated only 'ns:name@ver' as fully qualified.
"""
from __future__ import annotations

import importlib
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from matrix_cli.commands import resolution

NAME = "io.github.github/github-mcp-server"


def item(h, ver, typ="mcp_server", name=NAME):
    return {"id": f"mcp.io-github-github-github-mcp-server.stdio.{h}@{ver}", "type": typ, "name": name, "version": ver}


ITEMS = [item("0ed40d790b", "0.19.1"), item("2f31fb334a", "0.20.2"), item("315b825e11", "0.19.1-test"),
         item("aaaaaaaaaa", "9.9.9", typ="mcp_server", name="com.other/github-mcp-server")]


class FakeHub:
    def __init__(self, items):
        self.items, self.queries = items, []
        self.base_url = "http://hub.test"

    def search(self, q, limit=20, **kw):
        self.queries.append(q)
        ql = q.lower()
        return {"items": [i for i in self.items if ql in i["name"].lower()], "total": 0}

    def entity(self, eid):
        for i in self.items:
            if i["id"] == eid:
                return i
        raise RuntimeError("404 GET /catalog/entities failed (404)")


@pytest.fixture
def cfg(tmp_path):
    return SimpleNamespace(hub_base="http://hub.test", token=None, home=tmp_path)


def test_catalog_uid_is_fully_qualified_without_network(cfg):
    hub = FakeHub([])
    uid = ITEMS[1]["id"]
    assert resolution._is_catalog_uid(uid)
    assert resolution.resolve_fqid(hub, cfg, uid).fqid == uid
    assert hub.queries == []
    for not_uid in (NAME, "github", "mcp_server:hello@1.0.0", "mcp.x@"):
        assert not resolution._is_catalog_uid(not_uid)


def test_registry_name_resolves_to_latest_stable_catalog_id(cfg):
    hub = FakeHub(ITEMS)
    res = resolution.resolve_fqid(hub, cfg, NAME)
    assert res.fqid == ITEMS[1]["id"]          # 0.20.2: newest stable, same name only
    assert hub.queries[0] == NAME              # searched as typed, not as the slug


def test_registry_name_with_version(cfg):
    hub = FakeHub(ITEMS)
    assert resolution.resolve_fqid(hub, cfg, NAME + "@0.19.1").fqid == ITEMS[0]["id"]


def test_old_docs_example_does_not_resolve(cfg):
    with pytest.raises(ValueError):
        resolution.resolve_fqid(FakeHub(ITEMS), cfg, "io.github.modelcontextprotocol/github")


def _show(monkeypatch, hub, *args):
    mod = importlib.reload(importlib.import_module("matrix_cli.commands.show"))
    monkeypatch.setattr(mod, "client_from_config", lambda c: hub)
    monkeypatch.setattr(mod, "load_config", lambda: SimpleNamespace(hub_base="http://hub.test", token=None,
                                                                    home=hub.home))
    return CliRunner().invoke(mod.app, list(args))


def test_show_resolves_a_name_and_reports_unknown_ids(monkeypatch, tmp_path):
    hub = FakeHub(ITEMS)
    hub.home = tmp_path
    ok = _show(monkeypatch, hub, NAME)
    assert ok.exit_code == 0, ok.output
    assert "0.20.2" in ok.output
    missing = _show(monkeypatch, hub, "io.github.modelcontextprotocol/github")
    assert missing.exit_code == 1, missing.output
    assert "Traceback" not in missing.output
    assert "no catalog entry" in missing.output.lower()


def test_versions_without_packaging_installed():
    """A plain `pip install matrix-cli` has no `packaging`: plain versions are stable."""
    k = resolution._fallback_version_key
    assert not resolution._is_prerelease(k("0.20.2"))
    assert resolution._is_prerelease(k("0.19.1-test"))
    assert k("0.20.2") > k("0.19.1") > k("0.9.9")
    assert sorted([k("1.10.0"), k("1.2.0"), k("1.9")])[-1] == k("1.10.0")


def test_no_bogus_alternative_note_for_older_versions(cfg, tmp_path_factory):
    res = resolution.resolve_fqid(FakeHub(ITEMS), cfg, NAME)
    assert not res.note, res.note
    tool = dict(item("bbbbbbbbbb", "1.0.0", typ="tool"), id="tool.io-github-github-github-mcp-server.bbbbbbbbbb@1.0.0")
    fresh = SimpleNamespace(hub_base=cfg.hub_base, token=None, home=tmp_path_factory.mktemp("h2"))
    res2 = resolution.resolve_fqid(FakeHub(ITEMS + [tool]), fresh, NAME)
    assert res2.fqid == ITEMS[1]["id"]
    assert "matrix install tool.io-github-github-github-mcp-server.bbbbbbbbbb@1.0.0" in res2.note
