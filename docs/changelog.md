<!-- docs/changelog.md -->

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.10] - 2026-12-30

### Added

- `matrix search` accepts several words without quotes: `matrix search Microsoft Learn`. Quotes still work.

## [0.1.9] - 2026-12-25

Needs matrix-python-sdk 0.1.13.

### Added

- `matrix install` installs catalog entries from their published manifest and
  prints the configuration to paste into an MCP client. It runs no third-party
  code and sends nothing to the Hub.
- `matrix mcp probe`, `mcp call`, `do` and `chat` speak Streamable HTTP (most
  remote servers) as well as SSE, with mcp 1.x and 2.x, and accept the alias
  of a remote server.

### Fixed

- `matrix install` crashed on every id the Hub returns, and reported ids with
  capital letters as not found.
- Remote servers keep their published URL; `/sse` was appended to all of them.
- `matrix run` explains stdio servers, which an MCP client starts itself.
- A failed search or request exits nonzero; it is no longer shown as 0 results.
- When the public Hub fails, its own error is shown, not that of the local
  development fallback.

### Added

- Standardized repository governance files (SECURITY.md, CONTRIBUTING.md,
  CODE_OF_CONDUCT.md, CODEOWNERS, .editorconfig, .gitattributes) as part of
  the Agent-Matrix alive-system synchronization.

## v0.1.3

* **Connector runner** supported end‑to‑end (pid=0; URL only)
* MCP client: one‑retry tolerance between `/sse` and `/messages/`
* Better error messages: show advertised tool names on call failure
* Runtime: `stop` is a no‑op for connectors; `doctor` acknowledges remote URL

## v0.1.2

* `matrix connection` (human/JSON; exit code 0/2)
* `matrix mcp` (probe/call; SSE; WS optional)
* Safer installs (no absolute paths leaked to the Hub)
* `matrix ps` shows URL; `--plain` & `--json`
* `matrix uninstall` with optional `--purge`
* TLS hardening
