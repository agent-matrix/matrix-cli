<!-- docs/quickstart.md -->

# Quickstart

## 1) Check the Hub

```bash
matrix connection
matrix connection --json
```

## 2) Search the catalog

```bash
matrix search "hello" --type mcp_server --limit 5
matrix search "vector" --mode hybrid --with-snippets --limit 3
```

## 3) Install safely

```bash
matrix install "Microsoft Learn MCP" --alias learn
```

## 4) Run + inspect

```bash
matrix run learn
matrix ps                # what is running, and where
matrix logs learn       # output of servers that run on your machine
```

## 5) MCP probe & call

Install the extra once: `pip install "matrix-cli[mcp]"`.

### By alias (auto‑discovers URL/endpoint)

Replace `<alias>` with the alias of a running server and `<tool>` with a name listed by `probe`.
A server hosted by its publisher may ask for an account.

```bash
matrix mcp probe --alias <alias>

# Common input forms (pick one):
matrix mcp call <tool> --alias <alias> --text "Say hello to Genoa"
matrix mcp call <tool> --alias <alias> --kv name=world
matrix mcp call <tool> --alias <alias> --args '{"name":"world"}'
# from stdin
echo '{"name":"world"}' | matrix mcp call <tool> --alias <alias> --args @-
```

### By explicit URL

```bash
# If your server exposes /messages/
matrix mcp probe --url http://127.0.0.1:41481/messages/

# If your server exposes /sse/ (many MCP servers do), note the trailing slash:
matrix mcp probe --url http://127.0.0.1:41481/sse/

# Call with explicit URL and JSON args
matrix mcp call hello --url http://127.0.0.1:41481/sse/ --args '{"name":"world"}'
```

> **Tip (bash/WSL):** Wrap JSON in **single quotes** so you don’t have to escape the inner double quotes.

## 6) Stop & uninstall

```bash
matrix stop learn
matrix uninstall learn --yes
```
