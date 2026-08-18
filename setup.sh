#!/usr/bin/env bash
# One-time environment setup for TTB Label Application Reviewer.
# Usage: ./setup.sh

set -euo pipefail
cd "$(dirname "$0")"

echo "TTB Label Application Reviewer — setup"
echo ""

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3.10+ is required. Install from https://www.python.org/downloads/"
  exit 1
fi

if ! python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'; then
  echo "Python 3.10+ is required."
  exit 1
fi

if [[ ! -d .venv ]]; then
  echo "Creating virtual environment..."
  python3 -m venv .venv
fi

echo "Installing dependencies (editable install)..."
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -e .

echo ""
echo "Setup complete."
echo ""
echo "Next steps:"
echo "  ./run.sh              Start the web UI at http://127.0.0.1:7860"
echo "  ./run.sh --share      Start with a public Gradio demo link"
echo "  label-match review <file.pdf>   Review from the command line"
echo "  python scripts/benchmark.py     Run bundled sample benchmark"
