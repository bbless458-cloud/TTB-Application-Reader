#!/usr/bin/env bash
# Start the TTB Label Application Reviewer web UI.
#
# First-time setup:  ./setup.sh
# Local UI:          ./run.sh
# Public demo link:  ./run.sh --share

set -euo pipefail
cd "$(dirname "$0")"

SHARE=0
PORT=7860

while [[ $# -gt 0 ]]; do
  case "$1" in
    --share) SHARE=1; shift ;;
    --port) PORT="$2"; shift 2 ;;
    *) echo "Unknown option: $1"; exit 1 ;;
  esac
done

if [[ ! -x .venv/bin/python ]]; then
  echo "Virtual environment not found. Running setup..."
  ./setup.sh
fi

export LABEL_MATCH_PORT="$PORT"
if [[ "$SHARE" -eq 1 ]]; then
  export LABEL_MATCH_SHARE=1
  export LABEL_MATCH_HOST=0.0.0.0
  echo "Public share link will appear below once the server starts."
fi

echo ""
echo "Starting TTB Label Application Reviewer on port $PORT..."
echo "Open http://127.0.0.1:$PORT after OCR models finish loading."
echo ""
.venv/bin/python -m label_matcher.app
