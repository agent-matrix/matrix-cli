#!/usr/bin/env bash
# Runs the example shown on www.matrixhub.io with the installed `matrix` command,
# as a new user would. Keep it the same as lib/cliExample.ts in the website.
set -euo pipefail

MATRIX_HOME="$(mktemp -d)"
export MATRIX_HOME
trap 'rm -rf "$MATRIX_HOME"' EXIT

matrix --version
matrix install "Microsoft Learn MCP" --alias learn
matrix run learn
answer="$(matrix do learn "What is Azure Functions?")"
printf '%s\n' "${answer:0:400}"
grep -qi "serverless" <<<"$answer" || { echo "No useful answer from the example server." >&2; exit 1; }
matrix stop learn
matrix uninstall learn --yes
echo "The documented example works."
