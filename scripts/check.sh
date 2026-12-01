#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

echo "==> 1/5 Bytecode compilation check"
python3 -m compileall -q src tests paper/scripts

echo "==> 2/5 Unit tests (unittest)"
PYTHONPATH=src python3 -m unittest discover -s tests -v

echo "==> 3/5 Repository validation (schemas, configs, fixtures, phases, skills)"
PYTHONPATH=src python3 -m the_colonel validate

echo "==> 4/5 Environment doctor"
PYTHONPATH=src python3 -m the_colonel doctor

echo "==> 5/5 ShellCheck on scripts/check.sh"
shellcheck scripts/check.sh

echo "==> All checks passed."
