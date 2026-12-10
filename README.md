# Req2Trace

**From natural-language requirements to traceable design and code, with issue detection, classification and change impact.**

CSC-635 Data Science for Software Development, Utica University, final project (December 2026).
Team: Ashim, Suman, Ben and Shaurav Parajuli. All modules and the integration were developed collaboratively by the team.

![Architecture](docs/figures/arch.png)

Req2Trace integrates four modules into one pipeline that runs with one command:

| Step | Module | What it does | Output (in `runs/<run_id>/`) |
|---|---|---|---|
| 1 | Ingest | stable, versioned IDs (`REQ-0001@v1`) | `requirements.json` |
| 2 | **M1** issue detection (RaAAR + rules) | issues with verbatim evidence and clarification questions | `issues.json` (with evidence), `clarification_questions.json` |
| 3–5 | **M2** classification and refinement (EVIDENT-RC) | F/Q labels with quotes, resolutions, refined versions (`@v2`) | `classifications.json`, `resolutions.json`, `refined_requirements.json` |
| 6 | **M4** design and code (req2code) | use cases, class diagram (PlantUML), Python and Java code, all with `derived_from` | `use_cases.json`, `class_diagram.json`, `code_skeletons.json`, `artifacts/` |
| 7 | Trace links + **M3** (DoCIT) | explicit chain + candidate requirement→code links, coverage | `trace_links.json`, `coverage_report.json` |
| 8 | Change + **M3** impact | new version (`@v3`), suspect links, impacted artefacts | `requirement_changes.json`, `change_impact.json` |
| 9 | Report | full chains, trace matrix, coverage, impact, diagnostics | `REPORT.md`, `report.html`, `results/<run_id>.zip` |

## Quick start

```bash
git clone https://github.com/Shauravparajuli123/Req2Trace.git
cd Req2Trace
bash setup.sh                       # Windows: see RUN_GUIDE.md (PowerShell commands)
python -m pytest -q                 # 57 passed, 1 skipped
python -m integration.run_pipeline --run-id final1 \
  --change REQ-0001 "The system shall allow users to reset their password using MFA."
```

The cached runs in `cache/` let the whole pipeline and all tests run **without a GPU or LLM**. To run M4 live, start Ollama with `qwen2.5:7b-instruct` (`OLLAMA_HOST`); to run M2 live, set `EVIDENT_RC_PYTHON` to the M2 environment and pass `--s2-live`. Full instructions for laptop, Windows, Jetstream2 and Google Colab: [RUN_GUIDE.md](RUN_GUIDE.md).

## Example result (`runs/final1/`)

![Trace chain](docs/figures/chain.png)

| Measure | Value |
|---|---|
| Active requirements covered by a chain | 2 of 2 |
| Unsupported artefacts | 0 |
| Use case → class / class → code coverage | 50% / 100% |
| Python and Java compile | yes |
| M3 candidate links; M3 top file on M4's chain | 4; 2 of 2 |
| Change to MFA: links marked suspect / artefacts impacted | 9 / 4 (UC-02, CLS-User, User.java, model.py) |
| Tests | 57 passed, 1 skipped |

Open `runs/final1/report.html` in a browser for the full report.

## Repository layout

| Folder | Content |
|---|---|
| `shared/` | JSON contract (15 schemas), ID issuer, link builder, change handler, I/O |
| `integration/` | `run_pipeline.py` (one command), adapters for M1–M4, `report.py` |
| `external/` | each module's code, **unchanged** (M1 hand-off + detectors, M3 DoCIT Phase 1 + the M3 adapter, M4 req2code) |
| `tests/` | contract, unit and end-to-end tests (58) |
| `cache/` | cached LLM runs (M2 EVIDENT-RC, M4 req2code with Qwen) |
| `runs/` | run folders, including the final run `final1` |
| `data/` | demo input, contract examples, M1 rule test set |
| `docs/` | [architecture](docs/architecture.md), [module docs](docs/modules/), [results](docs/results.md), figures |
| `paper/` | final technical paper (LaTeX source and PDF) |

## Module documentation

- [M1 Issue detection](docs/modules/M1_issue_detection.md)
- [M2 Classification and refinement](docs/modules/M2_classification.md)
- [M3 Traceability, coverage and impact](docs/modules/M3_traceability.md)
- [M4 Design and code generation](docs/modules/M4_design_code.md)

## Honest limits

The integrated demonstration shows behaviour, not accuracy: there is no reference annotation for the integrated output yet. M1 runs RaAAR in saved-output mode (no checkpoint for new text); M2 runs live only in its own GPU environment; M3 links are lexical candidates for human review; artefacts are not regenerated after a change. Every run lists what was not assessed in its diagnostics. Details: [docs/results.md](docs/results.md).
