<!-- docs/index.md -->

# Matrix CLI

> **MatrixHub** is building the *pip of agents & MCP servers* — search, install, run, and connect.
>
> The **Matrix CLI** is a thin, fast UX over the Matrix Python SDK. It works with public and private Matrix Hubs.

## Why MatrixHub?

* **Discoverability** — Search a global catalog of agents, tools, and MCP servers.
* **One‑line installs** — Clean install plans; local materialization stays on your machine.
* **Runtime built‑in** — Start/stop processes, tail logs, and health‑check.
* **MCP‑native** — Probe and call tools over SSE/WS with zero boilerplate.
* **Enterprise‑grade TLS** — Honors corporate CAs via `SSL_CERT_FILE` / `REQUESTS_CA_BUNDLE`.

## CLI highlights

* `matrix search` — rich filters, JSON output for scripting
* `matrix install` — safe planning; no absolute paths sent to the Hub
* `matrix run`, `matrix ps`, `matrix logs`, `matrix stop`
* `matrix mcp probe` / `matrix mcp call` — attach to **local** or **remote** MCP
* `matrix connection` — Hub health (human + JSON)
* `matrix uninstall` — safe, scriptable removal

---

## Example (end‑to‑end)

```bash
# 1) Find a server
matrix search "microsoft learn" --limit 3

# 2) Install it by its name or catalog id, with an alias
matrix install "Microsoft Learn MCP" --alias learn

# 3) Connect to it and ask a question (no account needed)
matrix run learn
matrix do learn "What is Azure Functions?"

# 4) Clean up
matrix stop learn
matrix uninstall learn --yes
```

`matrix do` and `matrix mcp` need the extra: `pipx install "matrix-cli[mcp]"`.
This server is hosted by its publisher, so `run` connects to it instead of starting a
process on your machine.

---

## Environment variables

```bash
export MATRIX_HUB_BASE="https://api.matrixhub.io"   # or your private Hub
export MATRIX_HUB_TOKEN="..."                       # optional
export MATRIX_HOME="$HOME/.matrix"                  # optional (defaults to ~/.matrix)
# TLS / corporate proxies
export SSL_CERT_FILE=/path/to/ca.pem
# or
export REQUESTS_CA_BUNDLE=/path/to/ca.pem
```

---

## Project links

* Website: [https://matrixhub.io](https://matrixhub.io)
* CLI: published as `matrix-cli` (PyPI/pipx)
* SDK: `matrix-python-sdk`
