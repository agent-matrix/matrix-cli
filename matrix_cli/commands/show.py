# matrix_cli/commands/show.py
from __future__ import annotations

import json
import datetime as _dt
from typing import Any

import typer

from ..config import load_config, client_from_config
from ..util.console import error, warn

app = typer.Typer(help="Show entity details from the Hub")


def _default_json(x: Any):
    # Make datetimes and dates JSON-friendly; fallback to string
    if isinstance(x, (_dt.datetime, _dt.date)):
        return x.isoformat()
    try:
        return str(x)
    except Exception:
        return None


def _to_pretty_json(obj: Any) -> str:
    """
    Robustly turn SDK objects (Pydantic v2/v1 or other) into pretty JSON.
    Tries:
      - model_dump_json(indent=2)
      - model_dump(mode="json") → json.dumps(...)
      - dict() → json.dumps(...)
      - json.dumps(obj, default=_default_json)
      - str(obj) as absolute last resort
    """
    # Pydantic v2: best path
    dump_json = getattr(obj, "model_dump_json", None)
    if callable(dump_json):
        try:
            return dump_json(indent=2)  # pydantic v2 supports indent
        except TypeError:
            # Some versions may not accept indent
            return dump_json()

    # Pydantic v2 or v1: dump to a dict-like structure
    dump = getattr(obj, "model_dump", None)
    if callable(dump):
        try:
            data = dump(mode="json")  # v2 JSON-friendly types (dates → isoformat)
        except Exception:
            # Fallback: maybe v2/v1 without mode kw
            try:
                data = dump()
            except Exception:
                data = None
        if data is not None:
            return json.dumps(data, indent=2, sort_keys=False, default=_default_json)

    # Pydantic v1: .dict()
    as_dict = getattr(obj, "dict", None)
    if callable(as_dict):
        try:
            data = as_dict()
            return json.dumps(data, indent=2, sort_keys=False, default=_default_json)
        except Exception:
            pass

    # Try dumping with a default encoder
    try:
        return json.dumps(obj, indent=2, sort_keys=False, default=_default_json)
    except TypeError:
        # Last resort
        return json.dumps(str(obj), indent=2)


def _unreachable(cfg, err: Exception) -> None:
    error(f"could not reach the Matrix Hub at {cfg.hub_base}: {err}")
    raise typer.Exit(2)


def _missing(id: str, err: Exception) -> None:
    error(f"no catalog entry for '{id}' ({err})")
    warn(f'Find the exact id with: matrix search "{id}"')
    raise typer.Exit(1)


def _is_not_found(err: Exception) -> bool:
    code = getattr(err, "status_code", None) or getattr(getattr(err, "response", None), "status_code", None)
    return code == 404 or "404" in str(err) or "not found" in str(err).lower()


@app.command()
def main(id: str = typer.Argument(..., help="Fully-qualified ID of the entity")):
    """
    Show a Hub entity as pretty JSON.
    """
    from .resolution import _is_catalog_uid, _is_dns_or_conn_failure, resolve_fqid

    cfg = load_config()
    client = client_from_config(cfg)
    try:
        ent = client.entity(id)
    except Exception as first:
        if _is_dns_or_conn_failure(first):
            _unreachable(cfg, first)
        if not _is_not_found(first):
            error(f"lookup of '{id}' failed: {first}")
            raise typer.Exit(1)
        # Not an entity id as given: try it as a catalog name (no install, read-only).
        if _is_catalog_uid(id):
            _missing(id, first)
        try:
            fqid = resolve_fqid(client, cfg, id).fqid
        except Exception as e:
            if _is_dns_or_conn_failure(e):
                _unreachable(cfg, e)
            if isinstance(e, ValueError):  # the resolver found no matching entry
                _missing(id, first)
            error(f"lookup of '{id}' failed: {e}")
            raise typer.Exit(1)
        try:
            ent = client.entity(fqid)
        except Exception as e:
            if _is_dns_or_conn_failure(e):
                _unreachable(cfg, e)
            if _is_not_found(e):
                _missing(id, e)
            error(f"lookup of '{fqid}' failed: {e}")
            raise typer.Exit(1)
    typer.echo(_to_pretty_json(ent))
