#!/usr/bin/env bash
# The whole pipeline on the demo requirements (R1 password reset, R2 monthly report) plus the MFA change.
# Needs Ollama with qwen2.5:7b-instruct (OLLAMA_HOST, default http://127.0.0.1:11434) unless cache/s4_* has the run.
set -e
cd "$(dirname "$0")"
PYX=.venv/bin/python; [ -x "$PYX" ] || PYX=python3
RUN_ID=${1:-demo-$(date +%Y%m%d-%H%M)}
$PYX -m integration.run_pipeline --run-id "$RUN_ID" \
    --change REQ-0001 "The system shall allow users to reset their password using MFA."
