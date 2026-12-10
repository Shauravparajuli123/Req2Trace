# M4 Design and code generation

| Item | Detail |
|---|---|
| Method | req2code: rule-based extraction + coreference (Result 1), ambiguity detection/resolution for 6 types (Result 2), 4 LLM agents (use case, class+attribute, relationship, verifier) build one validated shared model; PlantUML diagrams, Python and Java code, compile + consistency checks |
| Model | Qwen2.5-7B-Instruct via Ollama, temperature 0, seed 1042, condition B (full method) |
| Integration | `s4_adapter.py` → `s4_runner.py` subprocess (S4_PYTHON, S4_MODEL, S4_BASE_URL), maps R1/UC1 to shared IDs, cached in `cache/s4_<key>/`; offline mock LLM for tests |
| Output | `use_cases.json`, `class_diagram.json`, `code_skeletons.json`, `artifacts/diagrams/*.puml`, `artifacts/code/` |

Benchmark (60 cases × 7 conditions × 3 runs = 1,260 runs, 4,792 LLM calls):

| Condition | Class F1 | Relation F1 | Inconsistencies/case | Python compiles |
|---|---|---|---|---|
| B (full method) | 0.634 | 0.318 | **1.62** | 1.00 |
| I (baseline) | 0.698 | 0.348 | 17.02 | 0.89 |
| Q (baseline) | 0.696 | 0.351 | 5.89 | 0.94 |
| O (baseline) | 0.663 | 0.316 | 3.13 | 0.99 |

B vs I/Q/O inconsistencies: Holm-corrected p ≤ 0.011. Class F1 is not non-inferior to I (difference −0.064, 90% CI −0.098 to −0.032): one shared model gives consistency, not higher accuracy.
