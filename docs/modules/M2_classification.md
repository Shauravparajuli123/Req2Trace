# M2 Classification and refinement

| Item | Detail |
|---|---|
| Method | EVIDENT-RC: small LLM must quote the words supporting each F/Q label; 8 nearest PROMISE examples (MiniLM); 5 samples, vote; unverifiable quote invalidates a label |
| Models | Llama-3.1-8B 4-bit (benchmarks); Qwen2.5-3B (cached demo run) |
| Integration mode | `s2_adapter.py` → `s2_runner.py` subprocess in the M2 env (`EVIDENT_RC_PYTHON`, `--s2-live`), cached in `cache/s2_<key>/` |
| Refinement | template resolutions per issue category; applying one writes a new requirement version |
| Output | `classifications.json`, `resolutions.json`, `refined_requirements.json` |

| Benchmark | Exact match | F+Q F1 | Other |
|---|---|---|---|
| PROMISE, 13 held-out projects (530) | 0.55 | 0.34 | macro-F1 0.82 |
| Dalpiaz-4 (331) | 0.61 | 0.44 | |
| iTrust (336) | 0.70 | n/a | F precision 0.95, recall 0.94 |
| 82 tender requirements | 0.57 | 0.53 | |
