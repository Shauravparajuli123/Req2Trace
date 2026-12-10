"""Test setup for M4 (req2code needs an LLM).

Order: S4_MODEL set by you -> used as is. Otherwise the real model (qwen) is used when Ollama answers or when a cached
qwen run for the test input exists in cache/s4_*. Only if neither is available, req2code's offline MOCK server is
started for the session: the tests then check the plumbing (formats, IDs, links), and every S4 file says
"MOCK LLM" in its diagnostics.
"""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _ollama_up() -> bool:
    host = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
    host = host if host.startswith("http") else "http://" + host
    try:
        with urllib.request.urlopen(host.rstrip("/") + "/api/tags", timeout=2) as r:
            return "qwen2.5:7b-instruct" in r.read().decode()
    except Exception:
        return False


def _qwen_cached() -> bool:
    sys.path.insert(0, str(ROOT))
    from integration.adapters import s4_adapter
    from shared.state import active_versions
    items = [{"ref": r["ref"], "text": r["text"]} for r in active_versions(ROOT / "runs" / "s1s2-2026-12-05")]
    key = s4_adapter._cache_key(items, {**s4_adapter._settings(), "model": "qwen"})
    return (ROOT / "cache" / f"s4_{key}" / "run_meta.json").exists()


@pytest.fixture(scope="session", autouse=True)
def s4_llm():
    if os.environ.get("S4_MODEL") or _ollama_up() or _qwen_cached():
        yield
        return
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    mock = ROOT / "external" / "s4_req2code" / "tools" / "mock_llm_server.py"
    proc = subprocess.Popen([os.environ.get("S4_PYTHON", sys.executable), str(mock), str(port)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close(); break
        except OSError:
            time.sleep(0.1)
    os.environ["S4_MODEL"], os.environ["S4_BASE_URL"] = "mock", f"http://127.0.0.1:{port}/v1"
    try:
        yield
    finally:
        proc.terminate()
        os.environ.pop("S4_MODEL", None); os.environ.pop("S4_BASE_URL", None)
