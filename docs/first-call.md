# Rehearse one local MCP call

This opt-in path uses the reviewed [SDK candidate](https://github.com/agent-matrix/matrix-python-sdk/commit/e540f0ed46ef1591b286fc5efc2cda85f81737b1) and the [hello calibration checkout](https://github.com/ruslanmv/hello-mcp/commit/28c4056f5d7e9f6f38e5289cdd933419ce76cd00). The server itself is pinned to source revision `c80b16a581ae8f4114bbc55850c64e7faef2600f`. Keep the two checkouts separate. Use Linux with user and network namespaces, Python 3.11 or 3.12, mcp 1.12.4 and pydantic 2.13.5. Nothing is downloaded by the command.

```sh
matrix first-call --checkout /path/to/hello-mcp
matrix first-call --checkout /path/to/hello-mcp --probe
matrix first-call --checkout /path/to/hello-mcp --yes --probe --json
```

1. Search the local test registry and compare the detail row against the SDK release key. This fixture is explicitly untested. No public catalog entry or trust badge is created.
2. Review the two file pins, stdio transport, required runtime and disposable target. Declining creates no alias. JSON mode needs explicit confirmation with `--yes`.
3. Install only the digest-checked server and calibration script in a new temporary directory. The private SDK alias store is separate from the user's home. The checkout's ordinary SSE runner is never used.
4. Only `--probe` calls the tool. The pinned calibration uses an isolated stdio process, exact schema, empty arguments, one greeting and a deadline. An unavailable sandbox stops the probe. Installation alone leaves the probe at `not_run`.
5. Remove the alias and temporary home on success or failure. Check `install`, `probe` and `uninstall` separately. A failure returns exit code 2 with remediation. Existing aliases and legacy commands retain their behavior.

For offline negative tests, `--registry FILE` accepts a JSON object with `items` and `detail` keyed by entity ID. Both rows must exactly match the pinned identity. A registry cannot choose the command, source path or target. A duplicate match, corrupt registry, inaccessible catalog, mismatched source or missing runtime stops before installation.

Set `MATRIX_HELLO_ROOT` to the trusted hello checkout and run `python -m pytest -q tests/test_lm_first_call.py`. The current published SDK version pin is unchanged. Builds without the new evidence reader report `sdk_required`. Coordinate the paired release before publishing. To disable, remove the first-call registration. No migration of installed components is needed.
