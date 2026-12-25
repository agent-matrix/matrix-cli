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


def test_community_id_resolves_without_search(cfg):
    hub = FakeHub([{"id": "olkot@0.1.1", "type": "mcp_server", "name": "OLKOT", "version": "0.1.1"}])
    assert resolution.resolve_fqid(hub, cfg, "olkot@0.1.1").fqid == "olkot@0.1.1"
    assert hub.queries == []


def test_public_hub_error_is_not_hidden_by_the_local_fallback(cfg, monkeypatch):
    class Down(FakeHub):
        def __init__(self, message):
            super().__init__([])
            self.message = message

        def search(self, q, **kw):
            raise ConnectionError(self.message)

    cfg.hub_base = "https://api.matrixhub.io"
    monkeypatch.setattr(resolution, "_try_local_client", lambda c: Down("local: connection refused"))
    with pytest.raises(ConnectionError, match="public: timed out"):
        resolution.resolve_fqid(Down("public: timed out"), cfg, NAME)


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


@pytest.mark.parametrize("ver,pre", [
    ("1.2.3", False), ("v1.2.3", False), ("V2.0", False), ("1.2.3+build.7", False),
    ("v1.2.3+sha.abc", False), ("1.2.3.post1", False), ("1.2.3-post2", False),
    ("1.2.4-rc.1", True), ("0.19.1-test", True), ("2.0.0a1", True), ("1.0.0.dev0", True),
])
def test_fallback_prerelease_detection(ver, pre):
    """Codex/Dot review on matrix-cli#5: prefixes and build metadata are not pre-releases."""
    assert resolution._is_prerelease(resolution._fallback_version_key(ver)) is pre


def test_fallback_sorts_prefixed_and_build_versions_like_plain_ones():
    k = resolution._fallback_version_key
    assert k("v1.2.3") == k("1.2.3") == k("1.2.3+build.7")
    assert k("v1.10.0") > k("1.9.9")


def test_resolver_without_packaging_keeps_prefixed_stable_versions(cfg, monkeypatch):
    import builtins
    real_import = builtins.__import__

    def no_packaging(name, *a, **k):
        if name == "packaging" or name.startswith("packaging."):
            raise ImportError("no packaging")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", no_packaging)
    items = [item("1111111111", "v1.2.3"), item("2222222222", "1.2.2"), item("3333333333", "1.2.4-rc.1")]
    assert resolution.resolve_fqid(FakeHub(items), cfg, NAME).fqid == items[0]["id"]


class Unreachable(FakeHub):
    """GET-only fixture: direct lookup 404, then the hub goes away."""

    def __init__(self, items, fail_on):
        super().__init__(items)
        self.fail_on = fail_on

    def search(self, q, limit=20, **kw):
        if self.fail_on == "search":
            raise ConnectionRefusedError()
        return super().search(q, limit, **kw)

    def entity(self, eid):
        if eid == NAME:
            raise RuntimeError("404 GET /catalog/entities failed (404)")
        if self.fail_on == "entity":
            raise ConnectionRefusedError()
        return super().entity(eid)


@pytest.mark.parametrize("fail_on", ["search", "entity"])
def test_show_reports_unreachable_hub_during_name_fallback(monkeypatch, tmp_path, fail_on):
    """Codex/Dot review on matrix-cli#5: a transport failure is exit 2, not 'no catalog entry'."""
    hub = Unreachable(ITEMS, fail_on)
    hub.home = tmp_path
    r = _show(monkeypatch, hub, NAME)
    assert r.exit_code == 2, r.output
    assert "could not reach the matrix hub" in r.output.lower()
    assert "no catalog entry" not in r.output.lower()


def test_show_non_404_error_is_not_reported_as_missing(monkeypatch, tmp_path):
    class Broken(FakeHub):
        def entity(self, eid):
            raise RuntimeError("500 GET /catalog/entities failed (500)")

    hub = Broken(ITEMS)
    hub.home = tmp_path
    r = _show(monkeypatch, hub, NAME)
    assert r.exit_code == 1, r.output
    assert "no catalog entry" not in r.output.lower()
    assert "500" in r.output
