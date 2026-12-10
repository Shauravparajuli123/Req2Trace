#!/usr/bin/env bash
# One-time setup (Linux / macOS / Jetstream2 / Colab): Python environment for the integration layer + M1, M3, M4.
# M2 runs from its cache (or its own environment with --s2-live). No GPU needed for setup.
# NO_VENV=1 bash setup.sh   installs into the current Python instead of .venv (e.g. Google Colab)
set -e
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
if [ "${NO_VENV:-0}" = "1" ]; then PYX=$PY; else $PY -m venv .venv; PYX=.venv/bin/python; fi
$PYX -m pip install -q --upgrade pip
$PYX -m pip install -q -r requirements-integration.txt -r requirements-s3s4.txt
$PYX -m spacy download en_core_web_sm -q
$PYX -m nltk.downloader -q wordnet omw-1.4
$PYX -m pytest -q
echo "setup done. Next: start Ollama with qwen2.5:7b-instruct (see RUN_GUIDE.md), then: bash run_demo.sh <run_id>"
