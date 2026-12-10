# DoCIT → Requirements Pipeline Integration Handoff

## What this is

This package adapts the **DoCIT Verification** code and outputs uploaded to the team project. DoCIT is a **requirements-to-code traceability** experiment, not an anaphoric ambiguity detector and not a missing-information detector. Its Phase 1 ranks candidate source-code files for each requirement. Its original prototype includes a TF-IDF baseline, draft glossary/context comparisons, and a Java static graph. The verification package contains benchmark experiments and saved outputs for iTrust, eTour, and SMOS; it does **not** already provide a supported online API for arbitrary new requirements.

The included `docit_traceability_adapter.py` is a **new integration wrapper**, not part of the original DoCIT project. It does not alter the original code.

## Which component owns this?

Place this behind **M3 (requirements ↔ code traceability)**, after M2 has produced or approved refined requirements and M4 has generated code skeletons or supplied existing code. M1's RaAAR issue detection is a separate upstream stage.

```
Requirements → S1 issue detection → S2 classification/refinement → S4 code artifacts
                                                        ↓                 ↓
                                    S3 DoCIT adapter: candidate requirement↔code links
                                                        ↓
                                      Human review → traceability and impact report
```

## Main entry point

```python
from docit_traceability_adapter import integrate_bundle

# Existing pipeline bundle with requirements and code_skeletons[].content
updated_bundle = integrate_bundle(bundle, mode='live', top_k=5, min_cosine=0.05)

# updated_bundle['trace_links']         -- proposed links, NEVER auto-verified
# updated_bundle['docit_traceability_report'] -- diagnostics and unlinked requirements
# updated_bundle['impact_reports']      -- potential downstream reviews when changes exist
```

**The adapter copies the input and returns new JSON.** It does not alter original files, retrain models, or execute arbitrary code from the generated artifacts. It does index supplied code text using TF-IDF, which is a lexical feature fit, **not a trained neural model**.

## Input contract (live mode)

Minimum shared JSON bundle:

```json
{
  "requirements": [
    {"requirement_id":"REQ-0001", "revision":1,
     "text":"The system shall allow users to reset their password."}
  ],
  "code_skeletons": [
    {"artifact_id":"CODE-RESET", "language":"python", "file_path":"generated/reset.py",
     "content":"class PasswordResetService: pass"}
  ]
}
```

All requirement records require `requirement_id` or `id`, a **positive integer `revision`** or an ID ending in `@vN`, and nonempty `text`. If `refined_requirements` contains an `approval_status: "approved"` revision, the adapter chooses the latest approved version for that requirement, while keeping the originals in the output. Pending refinements are never silently accepted.

The code artifacts may appear under `code_skeletons` or `artifacts`, or be provided separately as a JSON array. They must include a stable `artifact_id` and **actual `content` text**. A `file_path` alone is not enough; the wrapper will report skipped artifacts rather than reading arbitrary paths. Non-code artifacts (use cases, class diagrams) are not directly scored by this code-to-requirements adapter.

### Example output

```json
{
  "trace_id": "DOCIT-CANDIDATE-00001",
  "source_id": "REQ-0001@v1",
  "target_id": "CODE-RESET",
  "relation": "implemented_by",
  "status": "candidate",
  "score": 1.0,
  "extensions": {
    "method": "no_context",
    "raw_cosine_similarity": 0.23,
    "human_review_required": true
  }
}
```

*The score 1.0 is a **relative per-requirement min–max normalized similarity** and must not be called 100% confidence. The raw cosine above is illustrative; actual runs write their real value.*

## Two supported modes

### A. Live adapter: new team requirements + actual generated code (recommended for demo)

This uses DoCIT Phase 1's **no-context TF-IDF approach**: normalize identifiers, fit TF-IDF word unigram/bigram features on available code filenames and content, compare each requirement with code text, normalize scores within each requirement, and list the highest-scoring candidates with their raw cosine similarity. The adapter **does not** enable unreviewed glossary boosts, curated relationships, static Java graphs, UniXcoder, or neural training. It is a scoped, independent reimplementation of the baseline retrieval rules, not the full DoCIT experiment.

```bash
python -m pip install numpy scikit-learn
python docit_traceability_adapter.py \
  --mode live --bundle example_live_bundle.json \
  --top-k 3 --min-cosine 0.05 \
  --out demo_live_result.json
```

To integrate the real pipeline, replace `example_live_bundle.json` with your team's exported bundle containing **actual** code artifact content. The included example is an **illustrative integration fixture**, not proof of correct implementation links.

### B. Saved mode: original archived DoCIT iTrust/eTour/SMOS benchmark results

This reads the **actual** CSV schema produced by `DoCIT_Phase_1/run_experiment.py`:

`project, method, requirement, rank, target, score, recorded_link`

It requires an **explicit, honest ID crosswalk** linking a pipeline requirement to the corresponding benchmark project and requirement ID. It will not guess from similar wording. Do not map a new password-reset requirement to an unrelated iTrust use case just to obtain output.

The package includes one **real, unedited-header, five-row** sample of the saved ranking file, for iTrust's actual requirement `UC10E1.txt`.

```bash
python docit_traceability_adapter.py \
  --mode saved --bundle example_saved_bundle.json \
  --rankings example_saved_rankings_real.csv \
  --id-map example_saved_id_map.json \
  --project iTrust --method no_context --top-k 5 \
  --out demo_saved_result.json
```

To use the full original saved DoCIT rankings, extract the untouched `original_DoCIT_Verification.zip` and point `--rankings` to:

`DoCIT_Phase_1/outputs/preview_run/ranked_candidates.csv.gz`

**Important:** The `recorded_link` column is a published evaluation reference (gold link label). The adapter deliberately does **not** copy it into inference output or use it to choose results, to avoid test-label leakage. All outputs remain `status: "candidate"` until someone checks the code evidence.

## What the adapter adds to the pipeline

- **`trace_links[]`:** proposed `REQ-ID@vN → CODE-ID` edges, preserving the integration guide's `trace_id`, `source_id`, `target_id`, `relation`, `status`, `score` fields.
- **`docit_traceability_report`:** number of evaluated requirements and candidates, requirements without candidate links, and skipped artifacts.
- **`impact_reports[]`:** if the bundle has a `changes[]` list, it lists artifacts connected to the **old** requirement version and marks them `needs_review`. This is a conservative candidate-impact list, **not validated change-impact detection**.

Existing bundle fields and trace links remain untouched. The adapter never labels an unverified candidate as a verified link or calls zero matches proof that no implementation exists.

## Testing and verified facts

Run:

```bash
python -m unittest -v test_docit_traceability_adapter.py
```

Verified in the build environment: **10 tests passed**, including real source-schema parsing, label leakage prevention, version handling, no-match handling, output copying, and potential change-impact status.

Verified against uploaded DoCIT archive:
- The saved ranking file exists under `DoCIT_Phase_1/outputs/preview_run/ranked_candidates.csv.gz`.
- Its columns are exactly `project, method, requirement, rank, target, score, recorded_link`.
- A real five-row saved example is included, sourced from iTrust `UC10E1.txt` with `method=no_context`.
- Phase 1 README states **15 exploratory comparisons** across iTrust, eTour, and SMOS. Context review decisions were **blank**, so the verified-context conditions were not established by those outputs.
- Original DoCIT neural experiments use their own notebook; this adapter **does not** run those models.

## Install into the integrated repo

Copy just `docit_traceability_adapter.py` into something like:

`components/m3_traceability/docit_traceability_adapter.py`

In the orchestrator, after M4 has placed code skeletons and content in the bundle, call `integrate_bundle(...)` and hand the returned `trace_links` to human review. Keep the original unmodified DoCIT package in a separate `research_artifacts/` location. Run tests before merging.

## Limitations and expectations

1. **Archived DoCIT results are not RaAAR ambiguity-detection predictions.** DAMIR/ReqEval pronouns and iTrust/eTour/SMOS requirement/code pairs are different evaluation sets.
2. In live mode the adapter requires current code **content** and builds a lexical index; it does not automatically generate code, verify implementations, or detect semantic equivalence reliably.
3. A top-1 result is a **suggestion**, not proof. Scores are not probabilities or confidence estimates.
4. In saved mode, a crosswalk is required; otherwise the output contains no candidate links and explains why.
5. The DoCIT archive's glossary/relationship drafts are **unreviewed**; no automated acceptance is justified.
6. For validated traceability precision, recall, coverage, and change-impact metrics, the team must supply independently reviewed true links and evaluate on appropriate project-specific data.

**Original uploaded source:** `DoCIT_Verification-34AD(1).zip` (included unmodified in this handoff as `original_DoCIT_Verification.zip`).
