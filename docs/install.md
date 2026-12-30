<!-- docs/install.md -->

# Install

**Requirements**: Python **3.11 or 3.12**. Python 3.13 and newer are not supported yet.

## Recommended

```bash
pipx install matrix-cli
# If your default Python is 3.13 or newer:
pipx install --python python3.12 matrix-cli
```

## Virtualenv

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install matrix-cli
```

## Optional extras

```bash
# MCP client utilities (SSE, streamable HTTP and WebSocket)
pip install "matrix-cli[mcp]"
# Developer tools (lint/test/docs)
pip install "matrix-cli[dev]"
```

## Upgrading

```bash
pipx upgrade matrix-cli
# or
pip install -U matrix-cli
```

## Using local wheels (offline/dev)

If you built local wheels (e.g. the SDK: `matrix-python-sdk-0.1.13`), install them before the CLI:

```bash
pip install /path/to/wheelhouse/matrix_python_sdk-0.1.13-py3-none-any.whl
pip install matrix-cli==0.1.10
```
