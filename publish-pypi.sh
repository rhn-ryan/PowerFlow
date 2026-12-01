#!/usr/bin/env bash
set -e

cd "$(dirname "$0")"

# PyPI strictly requires the literal username __token__ (with two underscores on each side)
export TWINE_USERNAME="__token__"

echo "Publishing PowerFlow (powerflow-linux) to PyPI..."
echo "Using PyPI authentication with username: __token__"
echo "Please paste your PyPI API token (starts with pypi-) and press Enter:"
read -rsp "API Token: " TWINE_PASSWORD
echo
export TWINE_PASSWORD

if [ -z "$TWINE_PASSWORD" ]; then
    echo "Error: Token cannot be empty." >&2
    exit 1
fi

.venv/bin/twine upload --verbose dist/*

unset TWINE_PASSWORD
echo "Done!"
