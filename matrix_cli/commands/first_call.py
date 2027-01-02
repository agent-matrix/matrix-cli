"""Offline, disposable first-call rehearsal. Never execute commands in registry data."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
from contextlib import suppress
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated

import typer

ALIAS = "lm-hello"
ENTITY = "mcp_server:hello-mcp@0.1.0"
REVISION = "c80b16a581ae8f4114bbc55850c64e7faef2600f"
SERVER = "agents/hello_world/server_stdio.py"
CHECK = "scripts/hello_calibration.py"
PINS = {
    SERVER: "504ce3489a042e17f1dc1b662b72c88a9dc18a1c7f5d63e170f59658eb355210",
    CHECK: "2be79119d13ba555b8ae7336d6d36cae348d9de80134e0559d1e1b8dfae52506",
}
GREETING = "sha256:1150d659774cd02a2c5901ee590c963f968b410c7e300b064841115516a0ca43"
RELEASE = {
    "publisher": "io.github.ruslanmv",
    "product_id": "hello-mcp",
    "version": "0.1.0",
    "transport": "stdio",
    "artifact_digest": "sha256:" + PINS[SERVER],
}
HELP = {
    "catalog_offline": "Supply a readable local fixture registry or omit --registry.",
    "invalid_config": "Use a registry with items and matching detail objects.",
    "ambiguous": "Keep exactly one pinned hello-mcp release in the fixture registry.",
    "missing": "Restore the pinned hello fixture in the test registry.",
    "sdk_required": "Use the reviewed SDK build with matrix_sdk.evidence.",
    "wrong_release": "Check the release, transport and source digest in search and detail.",
    "missing_runtime": "Use Linux with unshare, Python 3.11 or 3.12, mcp 1.12.4 and pydantic 2.13.5.",
    "source_mismatch": "Use the pinned hello checkout with its original server and calibration files.",
    "probe_failed": "Check user and network namespace support and the pinned MCP runtime.",
    "local_error": "Check the disposable home and local file permissions.",
    "cancelled": "No files installed. Review the release before confirming.",
}


class Stop(Exception):
    """Contains a fixed diagnostic key only."""


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Stop("invalid_config")
        result[key] = value
    return result


def _catalog(path: Path | None) -> dict:
    if path is None:
        row = {
            "id": ENTITY,
            "name": "Hello",
            "type": "mcp_server",
            "version": "0.1.0",
            "evidence": {"status": "untested", "release": RELEASE},
        }
        return {"items": [row], "detail": {ENTITY: row}}
    try:
        if not path.is_file() or path.is_symlink():
            raise Stop("catalog_offline")
        if path.stat().st_size > 65536:
            raise Stop("invalid_config")
        data = json.loads(path.read_bytes(), object_pairs_hook=_unique)
    except OSError:
        raise Stop("catalog_offline") from None
    except (ValueError, RecursionError):
        raise Stop("invalid_config") from None
    if not isinstance(data, dict):
        raise Stop("invalid_config")
    return data


def _review(path, report):
    catalog = _catalog(path)
    items = catalog.get("items")
    if not isinstance(items, list) or not all(isinstance(row, dict) for row in items):
        raise Stop("invalid_config")
    matches = [row for row in items if row.get("id") == ENTITY]
    if not matches:
        raise Stop("missing")
    if len(matches) != 1:
        raise Stop("ambiguous")
    report["search"] = "found"
    details = catalog.get("detail")
    if not isinstance(details, dict) or not isinstance(details.get(ENTITY), dict):
        raise Stop("invalid_config")
    try:
        from matrix_sdk.evidence import ReleaseIdentity, decode_evidence
    except ImportError:
        raise Stop("sdk_required") from None
    expected = ReleaseIdentity.model_validate(RELEASE)
    for row in (matches[0], details[ENTITY]):
        observation = decode_evidence(row, expected=expected)
        # This is a local rehearsal with no public verification or enrollment.
        if (
            row.get("id") != ENTITY
            or observation.status != "untested"
            or not observation.release
            or observation.release.key != expected.key
        ):
            raise Stop("wrong_release")
    report.update(show="matched", evidence="untested", release=dict(RELEASE))


def _runtime():
    try:
        available = (
            sys.platform == "linux"
            and (3, 11) <= sys.version_info[:2] <= (3, 12)
            and shutil.which("unshare", path=os.defpath)
            and version("mcp") == "1.12.4"
            and version("pydantic") == "2.13.5"
        )
    except PackageNotFoundError:
        available = False
    if not available:
        raise Stop("missing_runtime")


def _sources(checkout):
    sources = {}
    for relative, digest in PINS.items():
        path = checkout / relative
        try:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
                raise Stop("source_mismatch")
            data = path.read_bytes()
        except OSError:
            raise Stop("source_mismatch") from None
        if hashlib.sha256(data).hexdigest() != digest:
            raise Stop("source_mismatch")
        sources[relative] = data
    return sources


def _probe(home, target, report):
    report["probe"] = "uncertain"
    # Run only the locally copied and digest-checked LM-046 calibration.
    with subprocess.Popen(
        [sys.executable, "-I", "-B", CHECK, "--timeout", "10"],
        cwd=target,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={
            "HOME": str(home),
            "MATRIX_HOME": str(home / ".matrix"),
            "TMPDIR": str(home),
            "LANG": "C.UTF-8",
            "PATH": os.defpath,
        },
        start_new_session=True,
    ) as proc:
        try:
            output, _ = proc.communicate(timeout=15)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
            with suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            if isinstance(exc, KeyboardInterrupt):
                raise
            raise Stop("probe_failed") from None
    try:
        data = json.loads(output)
    except ValueError:
        raise Stop("probe_failed") from None
    if not isinstance(data, dict):
        raise Stop("probe_failed")
    report["calls"] = 1 if data.get("calls_sent") == 1 else 0
    if (
        proc.returncode != 0
        or data.get("exit_code") != 0
        or report["calls"] != 1
        or data.get("revision") != REVISION
        or data.get("source_sha256") != PINS[SERVER]
        or data.get("transport") != "stdio"
        or data.get("tool") != "hello"
        or data.get("verdict") != "pass"
        or data.get("reason") != "exact_greeting"
        or data.get("artifact")
        != {"ref": "fixture://hello/response", "digest": GREETING}
    ):
        if data.get("verdict") == "fail":
            report["probe"] = "failed"
        raise Stop("probe_failed")
    report.update(probe="passed", artifact=GREETING)


def _rehearse(sources, probe, report):
    from matrix_sdk.alias import AliasStore

    with TemporaryDirectory(prefix="matrix-first-call-") as directory:
        home = Path(directory).resolve()
        target = home / ALIAS
        aliases = AliasStore(file=home / ".matrix" / "aliases.json")
        for relative, data in sources.items():
            dest = target / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        aliases.set(ALIAS, id=ENTITY, target=str(target))
        try:
            saved = aliases.get(ALIAS)
            if (
                not saved
                or saved.get("target") != str(target)
                or saved.get("id") != ENTITY
            ):
                raise Stop("local_error")
            report["install"] = "installed"
            if probe:
                _probe(home, target, report)
        finally:
            if not aliases.remove(ALIAS) or aliases.get(ALIAS):
                raise Stop("local_error")
            report["uninstall"] = "removed"


def main(
    checkout: Annotated[
        Path, typer.Option("--checkout", help="Pinned local hello checkout.")
    ],
    registry: Annotated[
        Path | None, typer.Option("--registry", help="Optional local fixture JSON.")
    ] = None,
    probe: Annotated[
        bool,
        typer.Option("--probe", help="Invoke the isolated hello tool exactly once."),
    ] = False,
    yes: Annotated[
        bool,
        typer.Option(
            "--yes", "-y", help="Confirm this disposable install and chosen probe."
        ),
    ] = False,
    json_out: Annotated[
        bool, typer.Option("--json", help="Machine output. Requires --yes to install.")
    ] = False,
):
    """Review, install and remove a pinned hello fixture in a temporary home."""
    report = {
        "search": "not_run",
        "show": "not_run",
        "install": "not_run",
        "probe": "not_run",
        "uninstall": "not_run",
        "alias": ALIAS,
        "target": "temporary-home/lm-hello",
        "revision": REVISION,
        "publication_eligible": False,
        "runtime": "Python 3.11–3.12 / mcp 1.12.4 / pydantic 2.13.5 / Linux unshare",
    }
    problem = None
    try:
        _review(registry, report)
        if not json_out:
            typer.echo(
                f"Search → show  {ENTITY}  stdio  untested  {RELEASE['artifact_digest']}"
            )
            typer.echo(
                f"Runtime  {report['runtime']}\nTarget  {report['target']} (disposable)"
            )
        _runtime()
        sources = _sources(checkout)
        action = (
            "Install, call hello({}) once and remove"
            if probe
            else "Install and remove only"
        )
        if not yes and (json_out or not typer.confirm(action + "?")):
            raise Stop("cancelled")
        _rehearse(sources, probe, report)
    except Stop as exc:
        problem = str(exc)
    except typer.Abort:
        problem = "cancelled"
    except OSError:
        problem = "local_error"
    if problem:
        report.update(error=problem, remedy=HELP[problem])
    if json_out:
        typer.echo(json.dumps(report, sort_keys=True))
    else:
        typer.echo(
            f"Install  {report['install']}   Probe  {report['probe']}   Uninstall  {report['uninstall']}"
        )
        if problem:
            typer.echo(HELP[problem])
    if problem:
        raise typer.Exit(2)
