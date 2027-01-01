#!/usr/bin/env bash
# Gate local: as mesmas checagens do CI, na ordem, parando na primeira falha.
# A última linha impressa é sempre CHECK_ALL_EXIT=<código>, também em falha,
# e o código de saída do script é esse código (docs/desenho/I3.md, item 9).
set -euo pipefail

on_exit() {
    local code=$?
    echo "CHECK_ALL_EXIT=${code}"
    exit "${code}"
}
trap on_exit EXIT

cd "$(dirname "$0")/.."

uv sync --frozen
uv run ruff check .
uv run ruff format --check .
uv run python scripts/check_sdist.py
uv run pytest -q
