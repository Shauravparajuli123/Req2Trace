# PROJECT_INTEGRATION_GUIDE.md

**Project:** LLM-assisted requirements analysis pipeline (four-student software engineering project)
**Purpose of this file:** the single shared reference for integrating the four student components into one working system, for humans and for AI assistants.
**Integration window:** 2 to 3 days.
**Document status:** v1.7 (5 Dec 2026: additional rules (`integration/issue_rules.py`) cover the issue types M1's code does not; S1 stage now covers every issue type of the brief except pronoun ambiguity on new text, see C.1 1b, H.4, K.1 #14; v1.6, 5 Dec 2026: M1's rule-based missing-information detector connected; R1 now uses it instead of the hand-written fixture, see C.1 1b, "Demo R1", H.4 and K.1 #14; v1.5, 30 Nov 2026: detector hook and labelled test set for M1's missing issue types, see H.4 and K.1 #14; v1.4, 20 Nov 2026: steps 6–9 plumbing built and tested with fake S3/S4, adapters ready for M3 and M4, see H.4; v1.3 closed the S1 integration with the files in hand, see K.2; v1.2 updated C.1, H.1, H.4, K.1 from M1's handoff files; v1.1 of 19 Nov used M1's document and the S1/S2 adapters). v1 written by M2. Sections about Students 1, 3 and 4 are based on the project brief only; every detail that depends on their code is marked `TBD` and must be filled in from their source.

---

## How to read this document

Every statement in this guide carries one of four status tags:

| Tag | Meaning |
|---|---|
| **[REQUIRED]** | Stated in the project brief. Not negotiable without the instructor. |
| **[EXISTING]** | Verified against existing source code. In v1 this applies only to M2, whose code the author has. |
| **[PROPOSED]** | The shared design suggested by this guide (contracts, IDs, folders, orchestration). The team must agree on it in Day 1. |
| **[TBD]** | Unknown. Must be obtained from the student who owns it. Never fill these in by guessing. |

Quick navigation:
[A. Context](#a-project-context-and-objectives) ·
[B. Architecture](#b-overall-system-architecture) ·
[C. Components](#c-detailed-component-documentation) ·
[D. Data contracts](#d-shared-data-contracts-and-json-schemas) ·
[E. Traceability](#e-complete-traceability-model) ·
[F. Technology](#f-technical-architecture-and-technology-recommendations) ·
[G. Repository](#g-github-repository-structure-and-collaboration) ·
[H. Integration procedure](#h-end-to-end-integration-procedure) ·
[I. Testing](#i-testing-and-evaluation) ·
[J. Timeline](#j-integration-timeline-and-priorities) ·
[K. Open questions](#k-known-limitations-and-open-questions) ·
[AI instructions](#ai-assistant-instructions--project-integration-mode)

---

## A. Project Context and Objectives

### A.1 Purpose [REQUIRED]

The system takes **raw natural-language software requirements** and turns them into **checked, classified, traceable requirements and design artifacts**. It uses data science, NLP and LLM-assisted techniques.

The system must:

1. Find requirement **issues**: ambiguity, inconsistency, overlap, missing information, conflicts, and other defects.
2. **Classify** requirements, and classify the detected issues.
3. **Propose resolutions** for issues and generate **clarification questions**.
4. Build **traceability** from requirements to downstream artifacts (use cases, classes, code).
5. Flag **unsupported artifacts** (design elements with no requirement) and **uncovered requirements** (requirements with no artifact).
6. Run **change-impact analysis** when a requirement changes.
7. Turn refined requirements into **use-case diagrams, class diagrams and code skeletons**.
8. Evaluate **consistency and coverage** between the requirements and the generated artifacts.
9. Keep everything in **one shared GitHub repository**.

### A.2 Workflow [REQUIRED]

```
Raw Requirements → Clean & Detect Issues → Classify Requirements → Use-Case Diagram
                 → Identify Missing Details → Class Diagram → Code Skeleton
```

The issue output follows **Requirement → Issue → Evidence → Explanation → Proposed Resolution**.
The full trace chain is **Requirement → Issue → Evidence → Explanation → Resolution → Use Case → Classes → Code**.

### A.3 Running example (used throughout this guide)

| Step | Content |
|---|---|
| Original requirement | `R1`: "The system shall allow users to reset their password." |
| Issue | Missing information: how the user's identity is verified before the reset |
| Evidence | the quote `"reset their password"`, plus the absence of any verification step |
| Quality attribute | Security |
| Proposed resolution | Specify the identity verification method (for example an emailed one-time link) |
| Use case | UC-03 Reset Password |
| Classes | `User`, `AuthenticationService`, `PasswordResetService` |
| Code | skeletons for those three classes |
| Change | R1 becomes "The system shall allow users to reset their password using MFA." |
| Expected impact | R1 changed; UC-03 may need changes; `AuthenticationService` may need MFA; the related code skeleton may need updating |

### A.4 Scope and deliverables

| Deliverable | Owner | Status |
|---|---|---|
| Issue detection with evidence, explanations, clarification questions | M1 | [TBD] implementation status |
| Requirement classification, issue classification, resolutions, relationship records | M2 | Requirement classification [EXISTING]; issue classification and resolutions [TBD], see C.2 |
| Traceability, unsupported/uncovered artifacts, change impact | M3 | [TBD] |
| Use-case diagrams, class diagrams, code skeletons, consistency/coverage | M4 | [TBD] |
| Shared contracts, orchestrator, end-to-end demo, repository | All | [PROPOSED] in this guide |

**Out of scope for the 2 to 3 day window:** retraining models, rewriting any component in another language or framework, a web UI (optional only), and production deployment.

---

## B. Overall System Architecture

### B.1 End-to-end architecture [PROPOSED]

The components stay as **separate Python modules** owned by their students. A thin **orchestrator** calls each one through an **adapter**. An adapter is a small wrapper that converts the component's own input and output into the shared JSON contract (Section D). All intermediate results are written as JSON files to a **run folder**, so any stage can be inspected, re-run or replaced by cached output.

```mermaid
flowchart TD
    RAW["Raw requirements<br/>(text / CSV)"] --> ING["Ingest & ID assignment<br/>(shared/ingest.py)"]
    ING --> S1["M1<br/>Issue detection"]
    S1 --> S2["M2<br/>Classification & resolution"]
    ING --> S2
    S2 --> REF["Refined requirements"]
    REF --> S4["M4<br/>Use cases → classes → code"]
    S4 --> S3["M3<br/>Traceability & change impact"]
    REF --> S3
    S3 --> REP["Reports: trace matrix,<br/>uncovered / unsupported,<br/>impact, coverage"]
    S4 --> REP
    subgraph STORE["Run folder (JSON files) + trace_links.json"]
    end
    S1 -.writes.-> STORE
    S2 -.writes.-> STORE
    S3 -.writes.-> STORE
    S4 -.writes.-> STORE
```

### B.2 Workflow with ownership

```mermaid
flowchart TD
    A["1. Raw requirements"] --> B["2. Clean + detect issues (S1)"]
    B --> C["3. Classify requirements + classify issues (S2)"]
    C --> D["4. Propose resolutions + clarification questions (S2 + S1)"]
    D --> E["5. Refined requirements (S2 output, human may edit)"]
    E --> F["6. Use-case diagram (S4)"]
    F --> G["7. Identify missing details (owner TBD, see K)"]
    G --> H["8. Class diagram (S4)"]
    H --> I["9. Code skeleton (S4)"]
    E --> J["10. Trace links req ↔ use case ↔ class ↔ code (S3)"]
    I --> J
    J --> K["11. Coverage, unsupported artifacts, change impact (S3 + S4)"]
```

### B.3 Component responsibilities (summary)

| Component | Consumes | Produces |
|---|---|---|
| Ingest (shared) | raw text or CSV | `requirements.json` with stable IDs |
| S1 Issue detection | `requirements.json` | `issues.json`, `clarification_questions.json` |
| S2 Classification and resolution | `requirements.json`, `issues.json` | `classifications.json`, `issue_classifications` (inside `issues.json`), `resolutions.json`, `refined_requirements.json` |
| S4 Design and code | `refined_requirements.json`, `classifications.json` | `use_cases.json`, `class_diagram.json`, `code_skeletons.json`, diagram files, `artifact_evaluation.json` |
| S3 Traceability and impact | refined requirements + S4 artifacts (+ earlier links) | `trace_links.json`, `coverage_report.json`, `change_impact.json` |

### B.4 Dependencies between components

| Dependency | Type | If it is missing |
|---|---|---|
| S2 needs S1's issues | soft | S2 still classifies requirements; resolutions are skipped |
| S4 needs S2's refined requirements | soft | S4 can run on the raw requirements; quality attributes are lost |
| S3 needs S4's artifacts | hard for req→design links | S3 can run on benchmark artifacts (iTrust/eTour) only |
| Everyone needs stable requirement IDs | **hard** | links break; this is the first thing to fix |

### B.5 How independently built components communicate [PROPOSED]

1. **Files first.** Every stage reads and writes JSON files that follow Section D. This needs no server, works in any language, and makes debugging easy.
2. **Python function calls.** The orchestrator imports each adapter (`integration/adapters/s1_adapter.py` and so on) and calls one function per stage.
3. **REST (optional).** Use it only if a component cannot run in the shared Python environment, for example because it needs a GPU machine or another language. Wrap that component in a small FastAPI service whose endpoints accept and return the same JSON contracts.

### B.6 Recommended integration architecture [PROPOSED]

"File-based pipeline with adapters" (sometimes called pipes and filters):

- **Why:** each student keeps working code; contracts are checked at the boundaries; each stage can be replaced by cached output when a model is slow or needs a GPU; nothing new needs to be learned.
- **Not recommended for 3 days:** microservices for everything, a message queue, a graph database, or rewriting components into one codebase.

---

## C. Detailed Component Documentation

### C.1 M1: Requirements Issue Detection (NLP), RaAAR

**Status of the evidence:**
- [S1-DOC] is what M1's document says.
- [HANDOFF] is from M1's handoff of 20 Nov (`S1_handoff.zip` + `ANSWERS.md`, unpacked in `external/s1_handoff_2026-11-20/S1_handoff/`): archived source (21 .py files), the first 30 lines of DAMIR `processed/train.jsonl`, the first 30 rows of `rq12_final_outputs/detection/roberta/seed_42/fold_2/predictions.csv`. M1's AI prepared it from **uploaded zip copies, not the Mac checkout**, so the Mac commit, installed versions, legacy prediction files and checkpoints on the Mac are still unconfirmed.
- [HANDOFF-2] is from M1's second handoff of 5 Dec (`RaAAR_M1_Missing_Info_Integration_Handoff.zip`, unpacked unchanged in `external/s1_detectors_2026-12-05/`): `missing_information_detector.py` (rule-based, standard library only), 9 unittest methods, demo input and results, `INTEGRATION_HANDOFF.md`, `VERIFIED_RUN.txt`.
- [RUN] means the integration ran it (19 and 20 November, 5 December 2026).
- [TBD] is still unknown.

**Contract decision (19 Nov):**
- The team contract is guide v1 Section D: one JSON file per type, `REQ-0001@v1` IDs, and evidence stored inside each issue.
- Four ideas were taken from M1's proposed contract:
  - `status` on issues;
  - envelope `diagnostics` with `not_assessed` / `not_implemented`;
  - `extensions` for tool-specific fields;
  - `approved_by` on resolutions.
- M1's single-bundle schema (`contract_version 1.0.0`, `R1` + `revision`) is **not** used. Its IDs map as follows:
  - `R1` → `source_id` of `REQ-0001`;
  - `ISS-R1-001` → `ISS-0001`;
  - `Q-R1-001` → `CQ-0001`.

| Item | Content |
|---|---|
| **1. Responsibilities** [REQUIRED] | Detect ambiguity, inconsistency, overlap, missing information and conflicts; give evidence and explanations; generate clarification questions. |
| **1a. What exists** [S1-DOC] | **RaAAR**: a research prototype for **anaphoric ambiguity**. Given a pronoun ("it", "its", "their"), it decides whether the pronoun is ambiguous (RoBERTa/SpanBERT detector) and ranks the nouns it could refer to (a separate ranking model). A rule-based evidence checker (`raaar_evidence.py`, `evidence_pipeline.py`) then checks a chosen noun's capability against outside documents. It reports `supported`, `missing`, `outdated`, `contradictory` or `refuted`. M1's document calls this "narrower than the full assignment". |
| **1b. What does not exist** [S1-DOC, HANDOFF] | Detectors for missing information, inconsistency, overlap and conflict, and question generation. M1's document: "do not fabricate". The handoff confirms all five as NOT FOUND in the code. `analyze_evidence` finds missing or contradictory *domain evidence* for a candidate noun, which is not the same thing.<br>• [HANDOFF-2] **Missing information now partly exists**: `detect_missing_information(requirements)` with 5 rules (`PASSWORD_RESET_VERIFICATION`, `NOTIFICATION_TRIGGER`, `NOTIFICATION_RECIPIENT`, `NOTIFICATION_CHANNEL`, `REPORT_RECIPIENT`); it flags a rule's keywords when the matching detail is absent from the same sentence, `status: "needs_review"`. M1's own notes: inconsistency, overlap, conflict, open-ended missing information and pronoun inference in this module are not implemented. Vague words, untestable and compound are not detected either.<br>• [RUN] 5 Dec: **additional rules** fill the other types: `integration/issue_rules.py` (M2, not M1; every issue has `method: "rule:<name> (integration)"`, `extensions.author: "integration"`). Rules: `vague_term`, `untestable`, `number_no_unit`, `sensitive_data`, `tbd`, `compound`, `conflict` (values or shall vs shall not), `overlap` (one requirement's content words contained in another's, synonyms merged), `mixed_terms` (synonym groups such as customer/client). A pronoun rule was tried and **dropped**: on the 12 DAMIR pronouns it handles (it/they/them), 0 flags agreed with gold (4 false, 4 missed). Pronoun ambiguity stays with RaAAR. |
| **2. Input** | [S1-DOC] One record per pronoun (JSONL): `{"id", "context", "pronoun", "position", "source", "candidates": [{"text", "label"}], "ambiguity_label"}`, built from the DAMIR (587) and ReqEval (109) Excel workbooks by `prepare_data.py`. RaAAR does not take plain requirement lists. The adapter matches records to requirements by requirement ID or identical text.<br>• [HANDOFF] `id` is **one pronoun occurrence**, not one requirement: DAMIR has 587 records but 562 distinct contexts (e.g. `RS3-235a`, `RS3-235b` share one).<br>• A `context` often holds **2 or 3 requirement sentences**, so it matches a shared requirement only if that requirement has the same text.<br>• `position` is copied from the DAMIR workbook; ReqEval has `null`. [RUN] On the 30 real records it is a **0-based token index with punctuation as separate tokens** (exact in 18 of 30; in the rest DAMIR's own tokenizer gives 2 to 11 fewer around ".3", hyphens or quotes). It is never a character offset.<br>• The processed text has **encoding damage** (`â€œ` for a curly quote); `load_raaar` repairs it (all 30 sample records clean after repair). |
| **3. Output** | [S1-DOC] Prediction CSVs in **two formats that don't match**: legacy (`prob_positive`, `predicted`; read by `run_raaar_pipeline.py`) and rq12 (`score`, `predicted_binary`; written by `rq12_train.py`). [HANDOFF] Real rq12 columns: `dataset, group, doc, id, pronoun, candidate, gold, score, predicted_binary, threshold`; the adapter ignores `gold`. A legacy file was **NOT FOUND** in the handoff. [RUN] All 30 real rows have `predicted_binary = 0`: scores 0.48 to 0.52 against threshold 0.525, while 10 of the 30 records are ambiguous by gold. Evidence statuses from `analyze_evidence` / `gate`. In the pipeline: `issues.json` (D.4) and `clarification_questions.json` (D.8), written by the adapter. |
| **4. Processing** | [S1-DOC] Read the record; check whether a pronoun applies; run the detector **only if a saved checkpoint or prediction exists**, otherwise `not_assessed`; list and rank the candidate nouns; optionally check evidence (only 4 capability patterns: `measure_temperature`, `send_data`, `display_data`, `activate_alarm`). |
| **5. Functions / interfaces** | [S1-DOC] `prepare_data.damir_examples`, `reqeval_examples`, `write_jsonl`; `raaar_evidence.Fact`, `analyze_evidence`, `gate`; `evidence_pipeline.extract_claims`, `run`; scripts `experiment_cv.py`, `rq12_train.py`, `rq12_report.py`, `raaar_demo.py`, `dashboard.py`. **Adapter** [RUN]: `integration/adapters/s1_adapter.py: detect_issues(requirements, *, issuer, raaar_records=None, raaar_predictions=None, reference_issues=None) -> {"issues", "clarification_questions", "diagnostics"}`; `load_raaar(records_jsonl, predictions_csv=None)` reads saved RaAAR files and repairs the encoding damage (`repair_text`). `integration/make_raaar_demo.py` builds `data/demo/raaar_sample/` from the handoff. M1's proposed name `analyze_requirements(requirements, context)` does not exist in their code; use `detect_issues`. |
| **6. Depends on** | [S1-DOC] Python 3.10, PyTorch 2.2.2, Transformers 4.40.2, scikit-learn, openpyxl, NumPy, pandas, Streamlit (dashboard); conda env `roberta-research`; Mac CPU. This **conflicts with S2** (Python 3.13, torch 2.15, transformers 5.22), so S1 runs in its own environment and the adapter reads its saved files. [HANDOFF] Saved model weights: **none found** in the archives. `--save_models` exists in `experiment_cv.py` and `rq12_train.py`, and `raaar_demo.py --model-path` loads a checkpoint for its fixed example scenarios only. **No command predicts on a new list of sentences.** Installed versions on the Mac were not measured. |
| **7. Data exchange** | The adapter builds one shared issue per RaAAR prediction with `predicted = 1`:<br>• `issue_type: "ambiguity"`, `source_type: "anaphoric_ambiguity"`.<br>• Evidence quote = the pronoun at its location, checked by `shared/verify.py`.<br>• `explanation` and a clarification question come from templates (`method: "template"`). They are adapter text, not RaAAR output.<br>• The candidate nouns and the detector score go in `extensions`; `confidence` stays `null` because the score is not calibrated.<br>• `ambiguity_label` (benchmark gold) is **never** used as a prediction.<br>• A requirement with no saved prediction gets an envelope diagnostic `not_assessed`. One `not_implemented` diagnostic per run lists the issue types S1 has no detector for. [RUN] 5 Dec: when M1's detectors run, the list is the types not in `s1_detectors.COVERS` (now `["missing_information"]`), so the run said "S1 detectors cover missing_information only; …". With the additional rules `COVERS` lists every issue type, so no `not_implemented` is written; a requirement with a pronoun and no saved RaAAR prediction still gets `not_assessed` (pronoun ambiguity on new text is not checked by anything). |
| **8. Integration needs** | Keep shared requirement IDs. The adapter locates the pronoun with these rules in order: `token_index` (DAMIR convention, punctuation as tokens), `char_offset`, `token_index_whitespace`, `unique_match` (the pronoun occurs once), `token_index_nearest` (the first occurrence at or after `position`). It records the rule used in `extensions.position_convention`. [RUN] All 30 real pronouns are located (18 `token_index`, 11 `unique_match`, 1 `token_index_nearest`). RaAAR does not split requirements, so no child IDs are needed now. |
| **9. Failure cases** | Unknown prediction format (adapter raises an error, no blind renaming); `position` that matches neither convention (offsets `null`, `verified` from the substring check only); record without prediction (`not_assessed`); no saved checkpoint (no live inference); several records per requirement (IDs are per pronoun, one issue each); a context spanning several requirements (no match, so `not_assessed`); a model that predicts 0 everywhere (no issues, which looks the same as "no ambiguity"). |
| **10. Testing** [RUN] | `tests/unit/test_s1_adapter.py` (4 tests) on **constructed** records: both prediction formats, position rules, gold never used, `not_assessed` path. `tests/unit/test_s1_real_handoff.py` (4 tests) on the **real** handoff files:<br>• records and predictions line up;<br>• every pronoun is located at the right place;<br>• real predictions give 0 issues and gold is not used;<br>• an issue built from a real record (prediction flipped to 1, marked constructed) passes the schema.<br>`tests/e2e/test_raaar_sample.py` (4 tests): encoding repair, loader, and steps 1–5 on the real DAMIR sample (S2 from cache).<br>All 24 integration tests pass (20 Nov). These test the conversion, not RaAAR's model quality. [HANDOFF] M1's own 5 unittest methods pass in their AI's container (Python 3.13), not yet on the Mac. |

**Demo R1.** R1 contains the pronoun "their", but it refers to "users", the only candidate, so RaAAR gives no issue. Since 5 Dec [RUN], the R1 issue `ISS-0001` (missing_information, quote "reset their password") comes from **M1's rule** `PASSWORD_RESET_VERIFICATION`:
- `detected_by: "S1"`, `method: "rule:PASSWORD_RESET_VERIFICATION"`; explanation and question are M1's text;
- it is a rule-based flag for human review, not a RaAAR or ML prediction;
- `missing_item` ("how the user's identity is verified before a password reset") is written by the integration in `s1_detectors.MISSING_ITEM`, one phrase per rule restating M1's question, and marked `extensions.missing_item_by: "integration"`; M2's resolution uses it.

The old manual fixture (`data/demo/reference_issues.json`, `detected_by: "reference_fixture"`) is used only when the detectors are switched off (`run_s1_s2 --no-detectors`) or raise `NotImplementedError`; the two are never combined. Never present the fixture as model output.

**Two meanings of "missing":**
- RaAAR's evidence status `missing` means no document supports a candidate noun's capability.
- The shared category `missing_information` (D.5) means a detail is missing from the requirement.

Do not map one to the other.

**S1 → S2 hand-off** [RUN]: S2 reads the adapter's `issues.json`.
- `classify_issues` sets `category` from `issue_type` and keeps `source_type`.
- It attaches the quality attribute from the requirement's S2 classification when that is Q. Otherwise it uses a keyword rule (`quality_attribute_source` says which).
- `propose_resolutions` creates one template resolution per issue, linked to the issue and its question.

---

### C.2 M2: Requirements Classification and Resolution (NLP)

#### C.2.1 Responsibilities [REQUIRED]

Classify requirements (functional, non-functional, quality attributes, constraints, etc.); classify issues; propose resolutions; keep the links between requirements, issues, evidence, explanations and resolutions.

#### C.2.2 What already exists [EXISTING]

The M2 code base is **EVIDENT-RC** (folder `c2/`, Python). It is an evidence-quoting LLM classifier for requirements.

| Aspect | Implementation |
|---|---|
| Entry script | `src/evident.py` (command-line) |
| Data loading | `src/data.py`. Common table schema: `req_id, source, project, text, F, Q, orig_class, attr` |
| Labels | **F** (functional: yes/no) and **Q** (quality: yes/no), independent, so a requirement can be F only, Q only, **F+Q** (both) or neither. For Q items, one of **7 quality attributes**: Usability, Performance, Security, Operational, Reliability, Maintainability, Legal |
| Retrieval | `all-MiniLM-L6-v2` embeddings (`models/minilm`, 44 MB); the 8 most similar labelled requirements from PROMISE, always including at least one F+Q example |
| LLM | Main runs: `Llama-3.1-8B-Instruct`, 4-bit (`unsloth/Meta-Llama-3.1-8B-Instruct-bnb-4bit`), Hugging Face transformers. Mac tests: `Qwen/Qwen2.5-1.5B-Instruct` or `Qwen2.5-3B-Instruct` |
| Decoding | JSON-schema-constrained (xgrammar). Model output: `F, F_span, Q, Q_span, attribute, explanation` |
| Sampling | 5 samples per requirement, temperature 0.7 |
| Verification | Each quote must appear word for word in the requirement, be shorter than the whole requirement and contain at least one content word; the explanation is at most 30 words; an attribute is required when Q = 1. Answers that fail are not counted. |
| Voting and confidence | Majority among verified samples. `confidence` = verified votes for the winning label / 5. `needs_review = confidence < tau` (tau = 0.6, a placeholder) |
| Output | One JSONL file per project/fold plus `run_meta.json` (model, prompt hash, settings) |
| Prompt | Version v4, frozen (hash `443b9c01876d`) |
| Baselines (evaluation only) | TF-IDF+SVM, BERT-base, RoBERTa-large, MiniLM (`src/pilot.py`, `src/transformer_baselines.py`). **Trained weights are not saved**; they would have to be retrained to be used in the pipeline. |
| Measured quality | 13 held-out PROMISE projects: exact match 0.55, F+Q F1 0.34, macro-F1 0.82. **iTrust (336 sentences): F recall 0.94, F precision 0.95, 84 false Q alarms, exact match 0.70.** A fine-tuned RoBERTa-large has higher exact match (0.78 on PROMISE, 0.90 on iTrust). The LLM's strength is finding F+Q requirements (87% recall on PROMISE), at the cost of many false F+Q labels. |

Real output record (one line of the JSONL, `samples` shortened):

```json
{"req_id": "P01-000", "project": "P01",
 "text": "The system shall refresh the display every 60 seconds.",
 "gold": {"F": 1, "Q": 1, "attribute": "Performance"},
 "F": {"label": 1, "span": "refresh the display"},
 "Q": {"label": 1, "span": "every 60 seconds"},
 "attribute": "Performance",
 "explanation": "refresh display with time limit",
 "samples_verified": 5, "confidence": 1.0, "needs_review": false,
 "retrieved": ["P05-012", "..."],
 "plain_vote": {"tuple": [1, 1, "Performance"], "share": 1.0},
 "span_agreement": {"F": 1.0, "Q": 1.0},
 "samples": ["... 5 raw samples with verified flags ..."]}
```

Command used today (example, external set):

```bash
python src/evident.py --backend hf --model unsloth/Meta-Llama-3.1-8B-Instruct-bnb-4bit --quant 4bit --fold postcutoff --k 8 --n 5
```

#### C.2.3 Gaps against the project brief (honest status)

| Required by the brief | Status | Minimal plan for integration |
|---|---|---|
| Classify F / NFR / quality attributes | **Done** (F, Q, F+Q, 7 attributes) | Wrap in adapter `classify_requirements()` |
| Classify **constraints** | **Not implemented.** The label set has no constraint class; environment/interface/platform requirements fall under Q "Operational" or "Maintainability" | Option A (fast): report constraints as `Q` + `Operational` and map them to `category: "constraint"` with a keyword rule (for example "shall run on", "must use", "shall comply with"). Option B (later): add a constraint label to the prompt. Team decision needed (K) |
| Classify **issues** from S1 | **Not implemented** | Rule-based mapping of S1's issue labels to the shared taxonomy (D.5); attach the related quality attribute from the requirement's classification |
| Propose **resolutions** | **Not implemented** (excluded from the EVIDENT-RC research scope) | Template per issue category (D.7), optionally refined by the same LLM with a verified quote of the problematic words |
| Keep **requirement → issue → evidence → explanation → resolution** links | **Partly** (requirement → label → evidence → explanation exists) | Produce `trace_links.json` entries of type `has_issue`, `resolved_by`, `classified_as` (E.1) |
| Process **new raw requirements** (not a dataset fold) | **Partly**: `run_items()` already labels any table using all of PROMISE as the example pool (used for the external sets) | Adapter builds the table from `requirements.json`, with placeholder gold labels, and calls `run_items()` (C.2.5) |

#### C.2.4 Input / output in the shared contract [PROPOSED]

- **Input:** `requirements.json` (D.2), optionally `issues.json` (D.3).
- **Output:** `classifications.json` (D.6), updated `issues.json` (adds `category`, `quality_attribute`), `resolutions.json` (D.7), `refined_requirements.json` (D.9).

Field mapping from the existing EVIDENT-RC record to the shared classification contract:

| EVIDENT-RC field | Shared field (D.6) |
|---|---|
| `req_id` | `requirement_id` (via the ID map in `run/id_map.json` when the source ID differs) |
| `F.label`, `Q.label` | `is_functional`, `is_quality` |
| derived from F and Q | `category`: F only → `functional`; Q only → `quality`; F+Q → `mixed`; neither → `other` |
| `attribute` | `quality_attribute` |
| `F.span`, `Q.span` | `evidence[]` with `aspect: "F"` / `"Q"`, `quote`, `verified: true` |
| `explanation` | `explanation` |
| `confidence`, `needs_review`, `samples_verified` | same names |
| `run_meta.json` model / prompt hash | `provenance` |

#### C.2.5 Processing steps of the adapter [PROPOSED]

1. Read `requirements.json` and build a pandas table with the EVIDENT-RC schema: `req_id` = shared requirement ID, `project` = `"INPUT"`, `F = 0`, `Q = 0`, `attr = None` (placeholders: `run_items()` copies gold labels into the record; they are ignored).
2. Load PROMISE (`data.promise()`) as the example pool and embed both sets with MiniLM (`pilot.embed`).
3. Call `run_items(P, E, table, E_table, "INPUT", llm, args, out_dir, {})`.
4. Convert each record with the table in C.2.4 and drop the `gold` field.
5. If `issues.json` is present: classify each issue (D.5), create a resolution (D.7), and write the links (E.1).
6. Write `refined_requirements.json`. In v1 a refined requirement = the original text plus the accepted resolutions as notes; a human or the LLM can rewrite the text (new version, E.4).

#### C.2.6 Functions / interfaces [PROPOSED]

```python
# integration/adapters/s2_adapter.py
def classify_requirements(requirements: list[dict], *, model: str, n: int = 5, k: int = 8,
                          tau: float = 0.6, cache_dir: str | None = None) -> list[dict]: ...
def classify_issues(issues: list[dict], classifications: list[dict]) -> list[dict]: ...
def propose_resolutions(issues: list[dict], requirements: list[dict]) -> list[dict]: ...
def refine_requirements(requirements, resolutions, accepted_ids: set[str] | None = None) -> list[dict]: ...
```

#### C.2.7 Dependencies

PyTorch, transformers, xgrammar, bitsandbytes (only for 4-bit on CUDA), pandas, numpy, scikit-learn, jsonschema. Versions in `c2/requirements.txt` (torch 2.15.0, transformers 5.22.1, xgrammar 0.2.8). It also needs the PROMISE CSV (example pool) and the MiniLM weights.

#### C.2.8 Integration requirements

- **Compute:** Llama-8B 4-bit needs a CUDA GPU with about 6 GB of free memory. On a laptop, use `Qwen2.5-1.5B/3B-Instruct` (pipeline check only; lower quality) or **cached outputs** produced on the GPU beforehand. The demo should use cached outputs plus one live call on R1.
- **Run time:** 5 samples × N requirements. Precompute for the demo set.
- **Labels are probabilistic.** Fix `--seed 42` so that cached and live runs are comparable.

#### C.2.9 Failure cases

| Failure | Effect | Handling |
|---|---|---|
| No sample passes verification | `F`, `Q` are `null`, confidence 0 | Mark `needs_review: true`; downstream treats it as "unclassified" |
| Many false F+Q labels (known weakness) | Q-only requirements are reported as mixed | Show confidence and quotes; a human confirms F+Q before S4 relies on it |
| Requirement text edited after classification | quotes no longer match | Classify again on the new version (E.4) |
| GPU busy or unavailable | No live classification | Use cached JSON |
| Unknown issue type from S1 | Cannot map to a category | Map to `other`, keep S1's original label in `source_type` |

#### C.2.10 Testing

- Contract validation of every output file.
- R1 → `is_functional: true`, quote `"reset their password"`; if `is_quality: true` then `quality_attribute: "Security"`.
- Every evidence quote is a substring of its requirement text.
- An issue of type `missing_information` on R1 gets a resolution that references the issue ID.
- Regression check: running the adapter on 20 PROMISE items reproduces the labels in the stored run (same model, seed and prompt).

**S2 → S3 and S4 hand-off:** S4 reads `refined_requirements.json` and `classifications.json`. The quality attribute tells S4 where non-functional concerns belong; for example, Security leads to an `AuthenticationService` class. S3 reads the same IDs and creates `requirement → use case` links, and reads the S2 links (`has_issue`, `resolved_by`) so that the full chain is in one place.

---

### C.3 M3: Traceability and Change-Impact Analysis (Deep Learning)

| Item | Content |
|---|---|
| **1. Responsibilities** [REQUIRED] | Build requirement-to-artifact traceability using benchmark datasets (iTrust, eTour) and embedding or deep-learning techniques; validate links; find unsupported or uncovered artifacts; analyse which artifacts a requirement change affects. |
| **2. Input** | [PROPOSED] `refined_requirements.json`, `use_cases.json`, `class_diagram.json`, `code_skeletons.json`, previous `trace_links.json`, and `requirement_changes.json` for impact runs. Benchmark format: [TBD] |
| **3. Output** | [PROPOSED] `trace_links.json` (D.10), `coverage_report.json` (D.16), `change_impact.json` (D.15) |
| **4. Processing steps** | [TBD]. Expected: embed requirement and artifact text → similarity → threshold or top-k → candidate links with scores → validation (thresholds, or for generated artifacts the explicit `derived_from` links from S4) → coverage → impact by following links from a changed requirement. |
| **5. Functions / interfaces** | [PROPOSED] `build_trace_links(requirements, artifacts, existing_links=None) -> list[dict]`; `coverage(requirements, artifacts, links) -> dict`; `change_impact(change, links, artifacts) -> dict`. Real names: [TBD] |
| **6. Depends on** | Stable IDs; S4 artifacts; embedding model [TBD] |
| **7. Data exchange** | Every link has `source_id`, `target_id`, `link_type`, `method` (`explicit`, `embedding`, `manual`), `score` and `status` |
| **8. Integration needs** | Benchmark results (iTrust/eTour) and the live pipeline should share the same link format, so that precision and recall code works on both |
| **9. Failure cases** | Artifact IDs not stable between S4 runs; similarity threshold tuned on iTrust does not fit generated artifacts; too many links (low precision); code artifacts as file paths vs class names |
| **10. Testing** | iTrust/eTour precision, recall, F2 or MAP against gold links; on R1, UC-03 / `PasswordResetService` must be linked; an artificial class with no requirement must be reported as unsupported; the R1 → MFA change must list UC-03 and `AuthenticationService` |

**Shared data point:** M2 has already run on **iTrust** (the FTLR version, 336 sentences from 131 use cases; Zenodo 10.5281/zenodo.7867845). If M3 uses the same iTrust release, the S2 labels for iTrust can be joined to S3's links by sentence or use-case ID. Whether the versions match: [TBD].

---

### C.4 M4: Requirements-to-Design and Code Transformation (Machine Learning)

| Item | Content |
|---|---|
| **1. Responsibilities** [REQUIRED] | Transform refined requirements into use-case diagrams, class diagrams and code skeletons; evaluate consistency and coverage; connect generated artifacts to the trace chain. |
| **2. Input** | [PROPOSED] `refined_requirements.json` and `classifications.json`. Actual input: [TBD] |
| **3. Output** | [PROPOSED] `use_cases.json` (D.11), `class_diagram.json` (D.12), `code_skeletons.json` (D.13), rendered diagrams (PlantUML/Mermaid source and images) and `artifact_evaluation.json` (D.16). Actual output: [TBD] |
| **4. Processing steps** | [TBD]. Expected: extract actors and actions → use cases → missing-detail check → nouns/entities → classes, attributes, methods, relations → code skeleton → consistency and coverage checks. |
| **5. Functions / interfaces** | [PROPOSED] `generate_use_cases(reqs, classifications) -> dict`; `generate_class_diagram(reqs, use_cases) -> dict`; `generate_code(class_diagram, language="python") -> dict`; `evaluate_artifacts(reqs, artifacts) -> dict` |
| **6. Depends on** | S2 refined requirements (or raw requirements as a fallback); ML/LLM model [TBD] |
| **7. Data exchange** | **Every generated element must carry `derived_from`**: the requirement IDs (and use-case IDs for classes, class IDs for code) it came from. This is the cheapest and most reliable source of trace links. |
| **8. Integration needs** | Keep IDs stable between runs (deterministic naming, E.2) so that S3 can compare versions |
| **9. Failure cases** | Elements with no `derived_from` (they will be reported as unsupported); renamed classes between runs breaking links; diagram tool not installed; invalid generated code |
| **10. Testing** | R1 → UC-03 "Reset Password" with actor `User`; classes `User`, `AuthenticationService`, `PasswordResetService`; generated Python passes `python -m py_compile`; coverage = share of requirements with at least one use case |

---

### C.5 How the outputs chain together

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant S1 as S1 Issues
    participant S2 as S2 Classify/Resolve
    participant S4 as S4 Design/Code
    participant S3 as S3 Trace/Impact
    O->>S1: requirements.json
    S1-->>O: issues.json, clarification_questions.json
    O->>S2: requirements.json + issues.json
    S2-->>O: classifications.json, resolutions.json, refined_requirements.json, links
    O->>S4: refined_requirements.json + classifications.json
    S4-->>O: use_cases.json, class_diagram.json, code_skeletons.json (with derived_from)
    O->>S3: requirements + artifacts + links so far
    S3-->>O: trace_links.json, coverage_report.json
    Note over O,S3: On a requirement change: requirement_changes.json → S3 change_impact.json
```

---

## D. Shared Data Contracts and JSON Schemas

> **[PROPOSED]** This is the common contract the team should agree on during Day 1. **No component is assumed to use it today.** Each student keeps their internal format; adapters convert to and from this contract.

### D.1 General conventions

| Rule | Value |
|---|---|
| Encoding | UTF-8 JSON, one file per artifact type per run |
| File envelope | `{"schema_version": "1.0", "run_id": "...", "generated_by": "S2", "created_at": "ISO-8601", "items": [ ... ]}` |
| Field names | `snake_case` |
| Booleans | `true` / `false` (not 0/1) in the shared contract |
| Missing values | `null` (never empty string) |
| Quotes / evidence | **verbatim substring** of the referenced requirement version's text |
| Confidence | number in `[0, 1]`, or `null` if not produced |
| Validation | `jsonschema` (Python) against `shared/schemas/*.schema.json`; every adapter validates its output before writing |

### D.2 ID conventions

| Object | Prefix and pattern | Example | Created by |
|---|---|---|---|
| Requirement | `REQ-\d{4}` | `REQ-0001` | Ingest |
| Requirement version | `<REQ-ID>@v<n>` | `REQ-0001@v2` | Ingest / change handler |
| Split child requirement | `<REQ-ID>.<letter>` | `REQ-0001.a` | S1 cleaning |
| Issue | `ISS-\d{4}` | `ISS-0001` | S1 |
| Evidence item | `EVD-\d{4}` | `EVD-0001` | creator of the parent object |
| Clarification question | `CQ-\d{4}` | `CQ-0001` | S1 (S2 may add) |
| Classification | `CLF-<REQ-ID>@v<n>` | `CLF-REQ-0001@v1` | S2 |
| Resolution | `RES-\d{4}` | `RES-0001` | S2 |
| Use case | `UC-\d{2,4}` | `UC-03` | S4 |
| Class | `CLS-<ClassName>` | `CLS-PasswordResetService` | S4 |
| Method / attribute | `<CLS-ID>.<name>` | `CLS-PasswordResetService.reset_password` | S4 |
| Code file / unit | `CODE-<path>` | `CODE-src/password_reset_service.py` | S4 |
| Trace link | `TL-\d{5}` | `TL-00001` | whoever creates the link |
| Change | `CHG-\d{4}` | `CHG-0001` | change handler |

Rules:
- IDs are **never reused** and **never renumbered**. A deleted requirement keeps its ID with `status: "deleted"`.
- The original ID from the source document (for example `R1`, `P01-005`, an iTrust file name) is kept in `source_id`. `run/id_map.json` maps `source_id → requirement_id`.
- Class IDs are derived from the class name, so they stay the same between S4 runs as long as the name does not change.

### D.3 Raw and identified requirements (`requirements.json`)

```json
{
  "schema_version": "1.0", "run_id": "2026-11-20-demo", "generated_by": "ingest",
  "items": [
    {
      "requirement_id": "REQ-0001",
      "version": 1,
      "source_id": "R1",
      "source_document": "demo_requirements.txt",
      "text": "The system shall allow users to reset their password.",
      "status": "active",
      "created_at": "2026-11-20T09:00:00Z"
    }
  ]
}
```

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "requirement.schema.json",
  "type": "object",
  "required": ["requirement_id", "version", "text", "status"],
  "properties": {
    "requirement_id": {"type": "string", "pattern": "^REQ-\\d{4}(\\.[a-z])?$"},
    "version": {"type": "integer", "minimum": 1},
    "source_id": {"type": ["string", "null"]},
    "source_document": {"type": ["string", "null"]},
    "text": {"type": "string", "minLength": 3},
    "status": {"enum": ["active", "changed", "deleted", "superseded"]},
    "parent_id": {"type": ["string", "null"]},
    "created_at": {"type": "string"}
  },
  "additionalProperties": true
}
```

### D.4 Issues with evidence and explanation (`issues.json`)

```json
{
  "issue_id": "ISS-0001",
  "requirement_ids": ["REQ-0001@v1"],
  "issue_type": "missing_information",
  "source_type": "missing_auth_detail",
  "category": "missing_information",
  "quality_attribute": "Security",
  "severity": "high",
  "evidence": [
    {"evidence_id": "EVD-0001", "requirement_id": "REQ-0001@v1",
     "quote": "reset their password", "char_start": 32, "char_end": 52, "verified": true}
  ],
  "explanation": "The requirement allows a password reset but does not say how the user's identity is verified first.",
  "detected_by": "S1",
  "confidence": 0.8,
  "clarification_question_ids": ["CQ-0001"]
}
```

| Field | Type | Rule |
|---|---|---|
| `requirement_ids` | list of versioned IDs | at least 1; overlap and conflict need at least 2 |
| `issue_type` | enum (D.5) | set by S1 when possible |
| `source_type` | string | S1's original label, kept unchanged |
| `category`, `quality_attribute` | enum | added by S2 |
| `severity` | `low`/`medium`/`high` or `null` | |
| `evidence[].quote` | string | substring of that requirement version's text; `verified` set by a shared check (`shared/verify.py`) |
| `char_start`, `char_end` | integers or `null` | 0-based Python slice positions |
| `explanation` | string | at most about 50 words |

**Evidence for an absence.** "Missing information" cannot be proven by a quote alone. The quote points at the words the missing detail belongs to, and the explanation states what is missing. EVIDENT-RC has the same limitation (a "no" label has no quote).

### D.5 Issue taxonomy (shared `category` enum)

| `category` | Meaning | Example |
|---|---|---|
| `ambiguity` | vague or multi-meaning wording | "fast", "user-friendly", "as appropriate" |
| `missing_information` | actor, condition, data, limit or step not stated | R1: how the identity is verified |
| `inconsistency` | terms or values used differently across requirements | "user" vs "customer" for the same role |
| `overlap` | two requirements state the same thing | duplicates, near-duplicates |
| `conflict` | two requirements cannot both hold | "logout after 5 min" vs "session lasts 30 min" |
| `untestable` | no measurable criterion | "shall be reliable" |
| `compound` | several requirements in one sentence | "shall log in and export reports" |
| `other` | anything else; keep `source_type` | |

### D.6 Requirement classification and quality attributes (`classifications.json`)

```json
{
  "classification_id": "CLF-REQ-0001@v1",
  "requirement_id": "REQ-0001@v1",
  "is_functional": true,
  "is_quality": false,
  "category": "functional",
  "quality_attribute": null,
  "is_constraint": false,
  "evidence": [
    {"evidence_id": "EVD-0101", "aspect": "F", "requirement_id": "REQ-0001@v1",
     "quote": "reset their password", "verified": true}
  ],
  "explanation": "names an action: reset the password",
  "confidence": 0.8,
  "samples_verified": 4,
  "needs_review": false,
  "provenance": {"component": "S2", "method": "EVIDENT-RC", "model": "Llama-3.1-8B-Instruct-bnb-4bit",
                 "prompt_hash": "443b9c01876d", "n": 5, "k": 8, "temperature": 0.7, "seed": 42}
}
```

| Field | Allowed values |
|---|---|
| `category` | `functional` (F only), `quality` (Q only), `mixed` (F+Q), `other` (neither), `unclassified` (no verified answer) |
| `quality_attribute` | `Usability`, `Performance`, `Security`, `Operational`, `Reliability`, `Maintainability`, `Legal`, or `null` |
| `is_constraint` | boolean or `null` if not computed (see C.2.3) |
| `confidence` | `samples_verified for winning label / n`; `null` for methods that give none |

Validation rules: `quality_attribute` must be `null` when `is_quality` is false and non-null when it is true; there must be one evidence item per positive aspect; `category` must agree with the two booleans.

> **Note on "non-functional".** The brief says "functional / non-functional". The shared contract uses `is_quality` (Q) because a requirement can be functional *and* have a quality aspect (`mixed`). For reports, "non-functional" = `category == "quality"`.

### D.7 Proposed resolutions (`resolutions.json`)

```json
{
  "resolution_id": "RES-0001",
  "issue_id": "ISS-0001",
  "requirement_id": "REQ-0001@v1",
  "resolution_type": "add_detail",
  "proposed_text": "The system shall allow registered users to reset their password after verifying their identity through a one-time link sent to their registered email address.",
  "rationale": "Adds the missing identity-verification step (Security).",
  "method": "template+llm",
  "status": "proposed",
  "confidence": null
}
```

| Field | Values |
|---|---|
| `resolution_type` | `rephrase`, `add_detail`, `split`, `merge`, `remove_duplicate`, `resolve_conflict`, `add_measure`, `ask_stakeholder` |
| `status` | `proposed`, `accepted`, `rejected`, `needs_stakeholder` |
| Rule | if the issue cannot be resolved without the stakeholder, use `ask_stakeholder` and link a clarification question |

Default template per category (fast, deterministic baseline):

| Issue category | Resolution type | Template |
|---|---|---|
| ambiguity | rephrase | Replace "{quote}" with a measurable statement. |
| missing_information | add_detail / ask_stakeholder | Specify {missing_item} for "{quote}". |
| inconsistency | rephrase | Use one term for {terms}. |
| overlap | merge / remove_duplicate | Merge {req_a} and {req_b} into one requirement. |
| conflict | resolve_conflict / ask_stakeholder | Decide which of {req_a} / {req_b} holds; record the decision. |
| untestable | add_measure | Add a measurable criterion for "{quote}". |
| compound | split | Split into one requirement per action. |

### D.8 Clarification questions (`clarification_questions.json`)

```json
{
  "question_id": "CQ-0001",
  "issue_id": "ISS-0001",
  "requirement_id": "REQ-0001@v1",
  "question": "How should the system verify a user's identity before allowing a password reset (email link, SMS code, security questions, MFA)?",
  "target_role": "product_owner",
  "answer": null,
  "status": "open"
}
```

`status`: `open`, `answered`, `dropped`. An answer may create a new requirement version (E.4).

### D.9 Refined requirements (`refined_requirements.json`)

```json
{
  "requirement_id": "REQ-0001",
  "version": 2,
  "previous_version": "REQ-0001@v1",
  "text": "The system shall allow registered users to reset their password after verifying their identity through a one-time link sent to their registered email address.",
  "applied_resolution_ids": ["RES-0001"],
  "change_reason": "refinement",
  "classification_id": "CLF-REQ-0001@v2",
  "status": "active"
}
```

A refinement **always creates a new version**. The old version is kept as `superseded`.

### D.10 Traceability relationships (`trace_links.json`)

```json
{
  "link_id": "TL-00001",
  "source_id": "REQ-0001@v2",
  "target_id": "UC-03",
  "link_type": "realized_by",
  "method": "explicit",
  "score": null,
  "status": "valid",
  "created_by": "S4",
  "created_at": "2026-11-20T10:00:00Z"
}
```

| `link_type` | From → To | Created by |
|---|---|---|
| `has_issue` | requirement version → issue | S1 (or S2 adapter) |
| `has_evidence` | issue → evidence | S1 |
| `classified_as` | requirement version → classification | S2 |
| `resolved_by` | issue → resolution | S2 |
| `asks` | issue → clarification question | S1 / S2 |
| `refined_to` | requirement version → newer version | S2 / change handler |
| `realized_by` | requirement version → use case | S4 (explicit) or S3 (embedding) |
| `designed_by` | use case → class | S4 / S3 |
| `implemented_by` | class → code unit | S4 |
| `traces_to` | requirement → artifact, inferred | S3 (benchmarks and gap filling) |

| `method` | `explicit` (generator recorded it), `embedding` (similarity), `rule`, `manual` |
|---|---|
| `status` | `valid`, `candidate` (not yet confirmed), `suspect` (source changed, E.4), `rejected` |
| `score` | similarity or classifier score for `embedding`; `null` for `explicit` |

### D.11 Use-case artifacts (`use_cases.json`)

```json
{
  "use_case_id": "UC-03",
  "name": "Reset Password",
  "actors": ["User"],
  "preconditions": ["User has a registered email address"],
  "main_flow": ["User requests a reset", "System sends a one-time link", "User sets a new password"],
  "includes": [], "extends": [],
  "derived_from": ["REQ-0001@v2"],
  "diagram_ref": "artifacts/diagrams/use_cases.puml"
}
```

### D.12 Class diagrams (`class_diagram.json`)

```json
{
  "classes": [
    {"class_id": "CLS-User", "name": "User",
     "attributes": [{"name": "email", "type": "str"}, {"name": "password_hash", "type": "str"}],
     "methods": [], "derived_from": ["UC-03", "REQ-0001@v2"]},
    {"class_id": "CLS-AuthenticationService", "name": "AuthenticationService", "attributes": [],
     "methods": [{"name": "verify_identity", "params": ["user: User", "token: str"], "returns": "bool"}],
     "derived_from": ["UC-03", "REQ-0001@v2"]},
    {"class_id": "CLS-PasswordResetService", "name": "PasswordResetService", "attributes": [],
     "methods": [{"name": "request_reset", "params": ["email: str"], "returns": "None"},
                 {"name": "reset_password", "params": ["token: str", "new_password: str"], "returns": "bool"}],
     "derived_from": ["UC-03", "REQ-0001@v2"]}
  ],
  "relations": [
    {"from": "CLS-PasswordResetService", "to": "CLS-AuthenticationService", "type": "dependency"},
    {"from": "CLS-PasswordResetService", "to": "CLS-User", "type": "association"}
  ],
  "diagram_ref": "artifacts/diagrams/classes.puml"
}
```

### D.13 Code skeletons (`code_skeletons.json`)

```json
{
  "code_id": "CODE-src/password_reset_service.py",
  "language": "python",
  "path": "artifacts/code/password_reset_service.py",
  "implements": ["CLS-PasswordResetService"],
  "derived_from": ["CLS-PasswordResetService", "UC-03", "REQ-0001@v2"],
  "checksum": "sha256:...",
  "compiles": true
}
```

Generated code should name its source inside the file too, so traces survive copying:

```python
# trace: REQ-0001@v2, UC-03, CLS-PasswordResetService
class PasswordResetService:
    def request_reset(self, email: str) -> None: ...
    def reset_password(self, token: str, new_password: str) -> bool: ...
```

### D.14 Requirement changes (`requirement_changes.json`)

```json
{
  "change_id": "CHG-0001",
  "requirement_id": "REQ-0001",
  "from_version": "REQ-0001@v2",
  "to_version": "REQ-0001@v3",
  "change_type": "modified",
  "old_text": "The system shall allow registered users to reset their password after verifying their identity through a one-time link sent to their registered email address.",
  "new_text": "The system shall allow users to reset their password using MFA.",
  "diff_summary": "verification method changed to MFA",
  "created_at": "2026-11-21T09:00:00Z"
}
```

`change_type`: `added`, `modified`, `deleted`.

### D.15 Change-impact analysis (`change_impact.json`)

```json
{
  "change_id": "CHG-0001",
  "impacted": [
    {"artifact_id": "UC-03", "artifact_type": "use_case", "path": ["REQ-0001@v2", "UC-03"],
     "impact": "may_require_change", "reason": "realizes the changed requirement", "score": null},
    {"artifact_id": "CLS-AuthenticationService", "artifact_type": "class",
     "path": ["REQ-0001@v2", "UC-03", "CLS-AuthenticationService"],
     "impact": "may_require_change", "reason": "new text mentions MFA, an authentication concern", "score": 0.71},
    {"artifact_id": "CODE-src/authentication_service.py", "artifact_type": "code",
     "path": ["REQ-0001@v2", "UC-03", "CLS-AuthenticationService", "CODE-src/authentication_service.py"],
     "impact": "may_require_change", "reason": "implements an impacted class", "score": null}
  ],
  "reclassification": {"before": "CLF-REQ-0001@v2", "after": "CLF-REQ-0001@v3", "changed": true},
  "new_issues": ["ISS-0007"],
  "links_marked_suspect": ["TL-00001", "TL-00002", "TL-00003"]
}
```

`impact`: `must_change`, `may_require_change`, `no_change_expected`, `obsolete`.

### D.16 Consistency and coverage results (`coverage_report.json`, `artifact_evaluation.json`)

```json
{
  "requirements_total": 12,
  "requirements_covered": 11,
  "uncovered_requirements": ["REQ-0009@v1"],
  "artifacts_total": 18,
  "unsupported_artifacts": [{"artifact_id": "CLS-ReportExporter", "reason": "no link to any active requirement"}],
  "coverage": {"req_to_use_case": 0.92, "use_case_to_class": 1.0, "class_to_code": 1.0},
  "consistency_checks": [
    {"check": "attribute_has_class", "requirement_id": "REQ-0001@v2", "quality_attribute": "Security",
     "passed": true, "detail": "Security concern realised by CLS-AuthenticationService"},
    {"check": "names_match", "artifact_id": "UC-03", "passed": true, "detail": "use-case verb matches requirement verb 'reset'"}
  ]
}
```

---

## E. Complete Traceability Model

### E.1 The chain and how each relationship is stored [PROPOSED]

```mermaid
flowchart LR
    R["Requirement<br/>REQ-0001@v1"] -- has_issue --> I["Issue<br/>ISS-0001"]
    I -- has_evidence --> E["Evidence<br/>EVD-0001"]
    I -. explanation field .-> X["Explanation"]
    I -- resolved_by --> S["Resolution<br/>RES-0001"]
    I -- asks --> Q["Question<br/>CQ-0001"]
    R -- classified_as --> C["Classification<br/>CLF-REQ-0001@v1"]
    R -- refined_to --> R2["REQ-0001@v2"]
    S -. applied in .-> R2
    R2 -- realized_by --> U["Use case<br/>UC-03"]
    U -- designed_by --> K1["CLS-User"]
    U -- designed_by --> K2["CLS-AuthenticationService"]
    U -- designed_by --> K3["CLS-PasswordResetService"]
    K2 -- implemented_by --> F2["CODE-.../authentication_service.py"]
    K3 -- implemented_by --> F3["CODE-.../password_reset_service.py"]
```

**Two storage mechanisms, one source of truth:**
1. Objects carry **embedded references** (`issue.requirement_ids`, `resolution.issue_id`, `class.derived_from`). These are written by the component that creates the object.
2. `trace_links.json` holds **every relationship as an edge**. A shared helper (`shared/links.py`) rebuilds the edges from the embedded references after each stage, and S3 adds inferred `traces_to` links with scores. All reports read **only** `trace_links.json`.

Explanation and evidence are stored *inside* the issue (fields `explanation`, `evidence[]`). Evidence also gets an ID so that it can be referenced on its own.

### E.2 How IDs are maintained

- Ingest assigns `REQ-xxxx` once. Every later stage refers to **versioned** IDs (`REQ-0001@v2`) in links, so old links stay meaningful after a change.
- Each component creates IDs only with its own prefix (D.2). It never edits another component's IDs.
- A shared counter file `run/id_counters.json` (or the helper `shared/ids.py`) issues new sequential IDs to avoid collisions.
- S4 derives class IDs from names; if a class is renamed, S4 writes a `refined_to`-style link `CLS-Old → CLS-New` (link type `renamed_to`) instead of silently dropping the old ID.

### E.3 Finding missing relationships, uncovered requirements and unsupported artifacts

| Check | Rule (run by `shared/links.py` or S3) |
|---|---|
| Uncovered requirement | active requirement version with no outgoing `realized_by`/`traces_to` link with status `valid` |
| Unresolved issue | issue with no `resolved_by` link and no open `asks` link |
| Unsupported use case | use case with no incoming `realized_by`/`traces_to` from an active requirement version |
| Unsupported class | class with no incoming `designed_by` from a supported use case and no direct `traces_to` from a requirement |
| Unsupported code | code unit with no incoming `implemented_by` from a supported class |
| Broken reference | any ID in an object or link that does not exist in the run folder |
| Stale link | link whose source is a `superseded` version and that has not been re-confirmed → `suspect` |

### E.4 Change propagation and version history

```mermaid
flowchart TD
    A["New text for REQ-0001"] --> B["Create REQ-0001@v3,<br/>mark v2 superseded,<br/>write CHG-0001"]
    B --> C["Re-run S1 + S2 on v3 only"]
    B --> D["Mark all links from v2 'suspect'"]
    D --> E["S3: follow suspect links downstream<br/>(UC → classes → code) = impact set"]
    E --> F["S3: also score v3 text against all artifacts<br/>(embedding) to find NEW candidates"]
    C --> G["change_impact.json"]
    E --> G
    F --> G
    G --> H["Human/S4 decides: regenerate or confirm"]
    H --> I["Confirmed links copied to v3 (status valid)"]
```

- **Nothing is deleted.** Old versions, old links and old artifacts stay in the history with their status, so the question "which design element came from which version?" can still be answered.
- Keep each run in its own folder (`runs/<run_id>/`) and commit demo runs to Git; the Git history is the archive.

### E.5 Worked example with R1

| Step | Objects created | Links |
|---|---|---|
| Ingest | `REQ-0001@v1` "The system shall allow users to reset their password." (`source_id: R1`) | |
| S1 | `ISS-0001` missing_information; `EVD-0001` quote "reset their password"; `CQ-0001` question on verification | `TL-1 REQ-0001@v1 has_issue ISS-0001`, `TL-2 ISS-0001 has_evidence EVD-0001`, `TL-3 ISS-0001 asks CQ-0001` |
| S2 | `CLF-REQ-0001@v1` (F = true; Q depends on the model; the issue gets `quality_attribute: Security`); `RES-0001` add_detail | `TL-4 REQ-0001@v1 classified_as CLF-...`, `TL-5 ISS-0001 resolved_by RES-0001` |
| Refinement | `REQ-0001@v2` with the verification step; v1 superseded | `TL-6 REQ-0001@v1 refined_to REQ-0001@v2` |
| S4 | `UC-03`; `CLS-User`, `CLS-AuthenticationService`, `CLS-PasswordResetService`; two or three code files | `TL-7 REQ-0001@v2 realized_by UC-03`, `TL-8..10 UC-03 designed_by CLS-*`, `TL-11..13 CLS-* implemented_by CODE-*` |
| S3 | coverage: REQ-0001@v2 covered; no unsupported artifacts | optional `traces_to` links with scores confirming TL-7..10 |
| Change | `REQ-0001@v3` "...using MFA."; `CHG-0001` | TL-7..13 marked `suspect`; impact = UC-03, CLS-AuthenticationService (MFA), CLS-PasswordResetService, related code |

Final chain for the report:

```
REQ-0001@v1 → ISS-0001 → EVD-0001 ("reset their password") → explanation → RES-0001
  → REQ-0001@v2 → UC-03 → {User, AuthenticationService, PasswordResetService} → code files
```

---

## F. Technical Architecture and Technology Recommendations

### F.1 Required or already in use

| Area | Technology | Status |
|---|---|---|
| Language | Python | M2 [EXISTING]; others [TBD] |
| Data exchange | JSON files, jsonschema validation | [REQUIRED by this guide] |
| Repository | GitHub, one shared repository | [REQUIRED] |
| S2 NLP/LLM | PyTorch, Hugging Face transformers, xgrammar, MiniLM sentence embeddings, Llama-3.1-8B (4-bit) | [EXISTING] |
| S3 data | iTrust / eTour benchmarks | [REQUIRED]; exact files [TBD] |
| S3 models | embeddings / deep learning | [TBD] |
| S4 models | machine learning for transformation | [TBD] |

### F.2 Recommended (only where needed)

| Need | Recommendation | Why |
|---|---|---|
| Module integration | One orchestrator `integration/run_pipeline.py` importing four adapter modules | smallest change, no server |
| A component that cannot share the Python environment | FastAPI + uvicorn wrapper exposing `POST /run` with the shared JSON | only for that component |
| LLM on GPU vs laptop | Run S2 (and any other LLM stage) on the GPU in advance; commit the JSON outputs as cache; the orchestrator option `--use-cache` reads them | demo works offline |
| Embedding-based traceability | `sentence-transformers` (for example `all-MiniLM-L6-v2`, already used by S2) + cosine similarity; top-k or threshold tuned on iTrust | shared encoder avoids duplicate downloads |
| Diagrams | PlantUML text (renders on GitHub via an image or locally) **or** Mermaid (renders natively in GitHub Markdown) | Mermaid needs no install; pick one with S4 |
| Code skeletons | Python templates (Jinja2 or f-strings); check with `python -m py_compile` | simple, testable |
| Persistence | JSON files per run; optional SQLite only if queries become slow | no database setup needed |
| Testing | `pytest`, `jsonschema` | standard |
| Demo UI (optional) | Streamlit page that reads a run folder | only after the pipeline works |

**Do not introduce:** a graph database, message queues, Docker orchestration, a new LLM framework (LangChain etc.), or a rewrite of any component.

### F.3 Configuration

`config/pipeline.yaml` (proposed):

```yaml
run_id: 2026-11-20-demo
input: data/demo/requirements.txt
use_cache: {s1: false, s2: true, s3: false, s4: false}
s2:
  model: unsloth/Meta-Llama-3.1-8B-Instruct-bnb-4bit   # laptop: Qwen/Qwen2.5-1.5B-Instruct
  n: 5
  k: 8
  tau: 0.6
  seed: 42
s3:
  encoder: sentence-transformers/all-MiniLM-L6-v2
  link_threshold: TBD
s4:
  diagram_format: TBD   # plantuml | mermaid
  code_language: python
```

---

## G. GitHub Repository Structure and Collaboration

### G.1 Directory tree [PROPOSED]

```
requirements-pipeline/
├── README.md
├── PROJECT_INTEGRATION_GUIDE.md        # this file
├── config/
│   └── pipeline.yaml
├── shared/                              # owned by all; changes need 2 approvals
│   ├── schemas/                         # *.schema.json from Section D
│   ├── ids.py                           # ID creation and parsing
│   ├── io.py                            # read/write envelopes + validation
│   ├── verify.py                        # quote-is-substring check (same rule for all)
│   └── links.py                         # build trace_links.json, coverage checks
├── components/
│   ├── s1_issue_detection/              # M1 code, unchanged layout
│   ├── s2_classification/               # M2 code (EVIDENT-RC src/ + prompts)
│   ├── s3_traceability/                 # M3 code
│   └── s4_design_generation/            # M4 code
├── integration/
│   ├── adapters/
│   │   ├── s1_adapter.py
│   │   ├── s2_adapter.py
│   │   ├── s3_adapter.py
│   │   └── s4_adapter.py
│   ├── run_pipeline.py                  # orchestrator
│   └── apply_change.py                  # creates a new requirement version + CHG record
├── data/
│   ├── demo/requirements.txt            # R1 and 10 to 15 other requirements
│   └── benchmarks/                      # iTrust/eTour pointers (large files not committed)
├── runs/
│   └── <run_id>/                        # all JSON outputs, diagrams, code of one run
├── cache/                               # precomputed LLM outputs (JSON)
├── tests/
│   ├── unit/
│   ├── contracts/                       # validate sample files against schemas
│   └── e2e/test_password_reset.py
├── requirements.txt                     # shared core dependencies
└── components/*/requirements.txt        # component extras (torch, etc.)
```

### G.2 Ownership

| Path | Owner | Reviewer |
|---|---|---|
| `components/s1_*` | M1 | any |
| `components/s2_*`, `integration/adapters/s2_adapter.py` | M2 | any |
| `components/s3_*`, `integration/adapters/s3_adapter.py` | M3 | any |
| `components/s4_*`, `integration/adapters/s4_adapter.py` | M4 | any |
| `shared/`, `integration/run_pipeline.py`, `config/` | team | 2 approvals |

A `CODEOWNERS` file can enforce this.

### G.3 Dependencies

- Root `requirements.txt`: only what the shared code and orchestrator need (`jsonschema`, `pyyaml`, `pytest`, `numpy`, `pandas`).
- Each component keeps its own `requirements.txt`. Conflicting versions (for example two torch versions) are a known risk: check on Day 1 and, if needed, run that component in its own virtual environment and call it as a subprocess or via REST.
- Never commit model weights, `.env` files or tokens (`HF_TOKEN`). Add them to `.gitignore`.

### G.4 Branching, pull requests and merging

- `main`: always runs `pytest tests/contracts tests/e2e`.
- `integration`: the working branch for the 3 days.
- Feature branches: `s1/<topic>`, `s2/<topic>`, `s3/<topic>`, `s4/<topic>`, `shared/<topic>`.
- Pull request rules: small PRs; the description lists the files changed and the contract version; contract tests must pass; changes to `shared/schemas` need two approvals and a `schema_version` bump.
- Merge `integration` → `main` at the end of each day if the e2e test passes.

### G.5 Integration testing in GitHub

A GitHub Actions workflow running `pytest tests/unit tests/contracts` on every PR, using cached LLM outputs (no GPU in CI). The e2e test runs with `--use-cache`.

### G.6 Merge conflicts

- Components live in separate folders, so conflicts should appear mainly in `shared/` and `run_pipeline.py`.
- Rule: one person edits `run_pipeline.py` at a time (announce in the team chat).
- Generated files in `runs/` are never edited by hand; when they conflict, regenerate them.

---

## H. End-to-End Integration Procedure

### H.1 What to collect from each student (Day 1, first hour)

| Item | S1 | S2 | S3 | S4 |
|---|---|---|---|---|
| Source code (repo link or zip) | Repo https://github.com/programador-M1/RaAAR_Research_Code_Complete. **Archived copy received 20 Nov** (`external/s1_handoff_2026-11-20/S1_handoff/`code/, 21 .py files with SHA-256 prefixes in `SOURCE_INVENTORY.md`); Mac commit (`git rev-parse HEAD`) still needed | EVIDENT-RC `c2/` (provided) | TBD | TBD |
| How to run it (one command) | [S1-DOC] `python raaar_demo.py --scenario all`; `python evidence_pipeline.py --manifest ...`; `python rq12_report.py --out_dir rq12_final_outputs ...`. No command for a new requirement list [TBD] | `python src/evident.py ...` (C.2.2) | TBD | TBD |
| Python version and dependency list | [S1-DOC] Python 3.10, PyTorch 2.2.2, Transformers 4.40.2, scikit-learn, openpyxl, NumPy, pandas; conda env `roberta-research` (separate from S2). Installed versions on the Mac not yet measured | Python 3.13 locally; `c2/requirements.txt` | TBD | TBD |
| Hardware needs (GPU?) | [S1-DOC] Mac CPU | GPU for Llama-8B; CPU/MPS works with Qwen 1.5B/3B | TBD | TBD |
| One real input file and its output file | [S1-DOC] `processed/damir_all.jsonl`, `processed/reqeval_test.jsonl`; predictions in `rq12_outputs/` (rq12 format) or `cv_outputs/.../predictions.csv` (legacy). **Received 20 Nov:** 30 lines of `processed/train.jsonl` and 30 matching rows of an rq12 `predictions.csv`. Legacy file not found | `results/evident/.../P01.jsonl` | TBD | TBD |
| Data sets used | DAMIR (587 pronoun records), ReqEval (109); counts are pronouns, not requirements | PROMISE (625), Dalpiaz-4 (331), iTrust (336), 82 tender requirements | iTrust / eTour (version TBD) | TBD |
| Known limitations | anaphoric ambiguity only; no missing-information, overlap, conflict or inconsistency detection; no question generator; ranking results from one fold; evidence extractor knows 4 patterns; scores not calibrated; no saved checkpoints found; the 30 real sample predictions are all 0; encoding damage in processed text | many false F+Q labels; no constraint class; no resolutions yet | TBD | TBD |

### H.2 How to inspect the source code

For each component, write a one-page "component card" (template below) and add it under `components/<sX>/COMPONENT_CARD.md`:

```markdown
# Component card: S?
- Entry point(s):
- Main functions (name, input, output):
- Input format (example):
- Output format (example):
- Models / data files needed:
- Run time on the demo set:
- Deterministic? (seed):
- Overlaps with other components:
```

### H.3 Identify overlapping functionality

Likely overlaps to check:

| Overlap | Between | Decision rule |
|---|---|---|
| Text cleaning / sentence splitting | S1, S2, S4 | Use S1's cleaning once, in ingest; others consume the cleaned text |
| Evidence quote checking | S1, S2 | Use one shared `verify.py` (S2's rule: verbatim substring, normalised whitespace and case) |
| Quality-attribute detection | S1 (issue types), S2 (classification) | S2 owns attributes; S1 issues reference S2's attribute |
| Missing-detail detection | S1, S4 ("Identify Missing Details" step) | Decide owner (K.2) |
| Embedding model | S2 (retrieval), S3 (trace links) | Share `all-MiniLM-L6-v2` if S3 uses a sentence encoder |
| Requirement ↔ use-case links | S3 (inferred), S4 (explicit `derived_from`) | Explicit links are primary; S3's embedding links confirm them and fill gaps |

### H.4 Map existing functions to the shared architecture

Status 20 Nov: S1 and S2 rows filled from the integration code ([RUN] = run by the integration). For S3 and S4 the shared plumbing is built and [RUN] with **fake** components (`tests/fakes/fake_s3_s4.py`, hand-written for R1); the adapter functions are stubs for M3 and M4 to fill in (`START_HERE_S3_S4.md`).

| Stage | Shared function (adapter) | Existing function(s) it calls | Owner | Status |
|---|---|---|---|---|
| Ingest | `shared.ingest.ingest` | new | shared | [RUN] |
| Detect issues | `s1_adapter.detect_issues` | none yet: reads saved RaAAR records and predictions; a live call to the RaAAR detector or ranker is [TBD] | S1 | [RUN] saved-output mode (K.2): steps 1–5 on 28 real DAMIR contexts with 30 real records and rq12 predictions (`runs/raaar-2026-11-20/`: 0 issues, all predicted 0; S2 classified all 28), plus constructed records and the R1 fixture |
| Detect other issue types (ambiguity by vague words, untestable, missing information, compound, overlap, conflict, inconsistency) | `s1_detectors.detect` → `s1_adapter.convert_detector_issues` (quotes checked; bad issues dropped with a warning); replaces the hand-written R1 issue | `missing_information_detector.detect_missing_information` [HANDOFF-2] (M1, loaded unchanged from `external/s1_detectors_2026-12-05/`) + `integration/issue_rules.detect` (**additional**) | S1 (+ additional rules) | [RUN] 5 Dec. **Test set** `data/s1_testset/` (16 requirements, 11 labelled; written by the integration, so not an independent measure): all detectors 10 of 11, 0 extra (`runs/s1-score-2026-12-05-all/`); M1's code alone 1 of 11 (`score_s1_detectors --m1-only`). Missed: R2 pronoun. **Real text** (`runs/s1-rules-check-2026-12-05/`, `flags.csv`, `summary.json`): PROMISE 625 requirements (each project = one document): 81 flags on 60 requirements; additional rules 28 (vague 15, overlap 9, untestable 2, compound 1, mixed terms 1), of which **21 judged real by the integration (one reader, not an agreement study)**: vague 12/15, overlap 6/9, untestable 2/2, compound 1/1, mixed terms 0/1. M1's notification rules 53 (channel 22, recipient 19, trigger 12); many recipients flagged although named ("notify the realtor", "the players", "building personnel"). DAMIR 28 contexts: 6 flags ("etc", "appropriate"). Recall on real text is unknown (no labels). Unit tests `tests/unit/test_issue_rules.py` (16) use sentences outside the test set, incl. the false alarms fixed on 5 Dec (versions, ranges, list markers, section numbers, 800x600, "available" as adjective, fit criteria in words, parallel requirements). Known weak spots: vague words with a target written as "one click"; "appropriate … as defined by"; synonym groups that are not always synonyms (client vs buyer); requirements sharing one sentence counted as overlap; compound flags noun-like verbs ("and order"). |
| Clarification questions | inside `s1_adapter.detect_issues` | new (templates); no RaAAR generator exists | S1 | [RUN] |
| Classify requirements | `s2_adapter.classify_requirements` | `evident.run_items`, `evident.HFBackend`, `pilot.embed`, `data.promise` (through `s2_runner.py` in S2's environment) | S2 | [RUN] live on R1, R2 |
| Classify issues | `s2_adapter.classify_issues` | new (rule mapping + keyword rule) | S2 | [RUN] |
| Propose resolutions | `s2_adapter.propose_resolutions` | new (D.7 templates) | S2 | [RUN] |
| Refine requirements | `s2_adapter.refine_requirements`, `supersede` | new | S2 | [RUN] |
| Steps 1–5 together | `integration/run_s1_s2.py: run()` | the functions above | team | [RUN] |
| Generate use cases | `s4_adapter.generate_use_cases` | S4's code [TBD] | S4 | stub; [RUN] with fake |
| Generate classes | `s4_adapter.generate_class_diagram` | S4's code [TBD] | S4 | stub; [RUN] with fake |
| Generate code | `s4_adapter.generate_code` | S4's code [TBD] | S4 | stub; [RUN] with fake |
| Explicit trace links | `shared.links.update_links` (from stored references and `derived_from`) | new | shared | [RUN] |
| Inferred trace links | `s3_adapter.build_trace_links` (added with `shared.links.add_links`) | S3's code [TBD] | S3 | stub; [RUN] with fake (no inferred links) |
| Coverage | `s3_adapter.coverage` (rules E.3) | S3's code [TBD] | S3 | stub; [RUN] with fake |
| Requirement change | `shared.change.apply_change` (new version, CHG item, downstream links `suspect`) | new | shared | [RUN] |
| Change impact | `s3_adapter.change_impact` | S3's code [TBD] | S3 | stub; [RUN] with fake |
| Steps 6–9 together | `integration/run_s3_s4.py: run()`; tests `tests/e2e/test_steps_6_9.py` (real-adapter tests skip until filled in) | the functions above | team | [RUN] with fakes |

Schemas for D.10–D.16 are in `shared/schemas/` and the guide's examples in `data/contract_examples/` pass them. `class_diagram.json` and `coverage_report.json` hold one item per diagram or report (the D.12 / D.16 object). A version created by a change request (D.14) has `change_reason: "change_request"` and no resolution.

### H.5 Adapt input/output formats

Each adapter has the same shape. Example for S2:

```python
# integration/adapters/s2_adapter.py  (sketch; EVIDENT-RC code is not modified)
import pandas as pd
from shared.io import read_items, write_items
from components.s2_classification.src import evident, data, pilot

def classify_requirements(reqs, *, llm, args, out_dir):
    tbl = pd.DataFrame({"req_id": [f'{r["requirement_id"]}@v{r["version"]}' for r in reqs],
                        "source": "pipeline", "project": "INPUT",
                        "text": [r["text"] for r in reqs],
                        "F": 0, "Q": 0, "orig_class": None, "attr": None})   # placeholder gold, ignored
    pool = data.promise()
    recs, _, _ = evident.run_items(pool, pilot.embed(pool.text.tolist()),
                                   tbl, pilot.embed(tbl.text.tolist()), "INPUT", llm, args, out_dir, {})
    return [to_shared_classification(r, args) for r in recs]   # mapping table C.2.4
```

`args` must contain the fields `run_items` reads: `variant`, `limit`, `k`, `no_fq_guarantee`, `n`, `temperature`, `max_tokens`, `probe`, `tau`, `seed`. Build them with the same defaults as the `evident.py` command line.

### H.6 Connect components (orchestrator)

```python
# integration/run_pipeline.py (sketch)
def main(cfg):
    run = RunFolder(cfg["run_id"])
    reqs = ingest(cfg["input"]); run.write("requirements", reqs)
    s1 = cached_or(run, "issues", lambda: s1_adapter.detect_issues(reqs), cfg)
    run.write("issues", s1["issues"]); run.write("clarification_questions", s1["clarification_questions"])
    clf = cached_or(run, "classifications", lambda: s2_adapter.classify_requirements(reqs, **cfg["s2"]), cfg)
    issues = s2_adapter.classify_issues(s1["issues"], clf)
    res = s2_adapter.propose_resolutions(issues, reqs)
    refined = s2_adapter.refine_requirements(reqs, res)
    art = s4_adapter.run_all(refined, clf)            # use cases, classes, code, evaluation
    links = shared.links.rebuild(run)                 # embedded refs → trace_links.json
    links += s3_adapter.build_trace_links(refined, art, links)
    run.write("trace_links", links)
    run.write("coverage_report", shared.links.coverage(run))
```

Each stage validates its output against the schema before writing (`shared/io.py`). A failed validation stops the run and names the file and field.

### H.7 Test the complete workflow

1. `pytest tests/contracts` (all sample files valid).
2. `python integration/run_pipeline.py --config config/pipeline.yaml` on `data/demo/requirements.txt`.
3. `pytest tests/e2e/test_password_reset.py` (I.3).
4. `python integration/apply_change.py REQ-0001 "The system shall allow users to reset their password using MFA."` then re-run the impact stage and check `change_impact.json`.

### H.8 End-to-end example (password reset)

| # | Command / stage | File written | What to check |
|---|---|---|---|
| 1 | ingest | `requirements.json` | R1 → `REQ-0001` v1 |
| 2 | S1 | `issues.json`, `clarification_questions.json` | `ISS-0001` missing_information, quote "reset their password", CQ about verification |
| 3 | S2 classify | `classifications.json` | `REQ-0001@v1` functional; evidence quote verified |
| 4 | S2 resolve | `issues.json` (category, attribute = Security), `resolutions.json` | `RES-0001` add_detail |
| 5 | refine | `refined_requirements.json` | `REQ-0001@v2` text includes identity verification |
| 6 | S4 | `use_cases.json`, `class_diagram.json`, `code_skeletons.json`, diagrams | UC-03, three classes, code compiles, all with `derived_from` |
| 7 | links + S3 | `trace_links.json`, `coverage_report.json` | full chain present; no unsupported artifacts |
| 8 | change | `requirement_changes.json`, `change_impact.json` | `REQ-0001@v3`; impacted: UC-03, CLS-AuthenticationService, code files; links marked suspect |
| 9 | negative check | add class `ReportExporter` by hand | reported as unsupported |

---

## I. Testing and Evaluation

### I.1 Unit tests (each student, own folder)

| Component | Minimum unit tests |
|---|---|
| shared | ID creation/parsing; envelope read/write; `verify.quote_in_text`; link rebuild from embedded refs |
| S1 | each issue detector on one positive and one negative example |
| S2 | `parse`, `verify`, `vote` on fixed samples (EVIDENT-RC functions); category mapping F/Q → category; template resolution per category |
| S3 | similarity → link with threshold; coverage on a toy graph; impact traversal on a toy graph |
| S4 | use-case extraction on R1; class extraction; generated code compiles |

### I.2 Component integration tests

| Pair | Test |
|---|---|
| S1 → S2 | S2 accepts S1's real `issues.json`; every issue gets a category and resolution or `ask_stakeholder` |
| S2 → S4 | S4 accepts `refined_requirements.json` + `classifications.json`; output has `derived_from` for every element |
| S4 → S3 | S3 finds all S4 artifacts; coverage computed; no broken references |
| change → S3 | changing one requirement marks exactly its downstream links suspect |

### I.3 End-to-end test scenarios

| Scenario | Input | Expected result |
|---|---|---|
| Happy path | R1 | Chain REQ → ISS → EVD → RES → REQ v2 → UC-03 → 3 classes → code; coverage 100% for REQ-0001 |
| Change | R1 → MFA | `change_impact.json` lists UC-03 and CLS-AuthenticationService; classification re-run on v3 |
| Unsupported artifact | add an unrelated class | listed in `unsupported_artifacts` |
| Uncovered requirement | add "The system shall export audit logs monthly." and skip S4 for it | listed in `uncovered_requirements` |
| Conflict | "Sessions expire after 5 minutes of inactivity." + "Sessions stay open for 30 minutes." | S1 `conflict` issue with both IDs; S2 `resolve_conflict` or `ask_stakeholder` |
| Overlap | two near-identical requirements | S1 `overlap`; S2 `merge` |
| Ambiguity | "The system shall respond quickly." | S1 `ambiguity`; S2 classifies Q only, Performance; resolution `add_measure` |
| No verified classification | very short or odd text | `category: unclassified`, `needs_review: true`, pipeline continues |
| Bad input | empty line, duplicate ID | ingest rejects or fixes with a logged warning |

### I.4 Classification evaluation (S2)

- **Measures:** per-label precision, recall and F1 for F and Q; macro-F1; exact match (both labels right); F+Q precision/recall/F1; attribute macro-F1; calibration (ECE) and error ranking (AUROC) of `confidence`.
- **Existing results** [EXISTING], EVIDENT-RC with Llama-3.1-8B 4-bit:

| Data | Exact match | F+Q F1 | Notes |
|---|---|---|---|
| PROMISE, 13 held-out projects (530) | 0.55 | 0.34 | macro-F1 0.82; F+Q recall 0.87 but 265 F+Q predicted for 63 true |
| Dalpiaz-4 (331) | 0.61 | 0.44 | |
| iTrust (336) | 0.70 | n/a | F recall 0.94, F precision 0.95, 84 false Q alarms |
| 82 post-cutoff tender requirements | 0.57 | 0.53 | provisional labels |

- **For the integrated demo**, the demo requirements have no gold labels. Report classification quality from the table above and show the classifications of the demo set with their quotes and confidence.

### I.5 Traceability precision and recall (S3)

- On iTrust/eTour gold links: precision, recall, F1 (or F2, which weights recall more, common in tracing), and MAP if links are ranked. Report the threshold or top-k chosen and where it was tuned.
- On the demo set: compare S3's embedding links with S4's explicit `derived_from` links (treat explicit links as reference): agreement precision and recall.

### I.6 Artifact coverage and consistency (S4 + S3)

| Measure | Definition |
|---|---|
| Requirement coverage | active requirement versions with ≥ 1 valid downstream link / all active versions |
| Use-case → class coverage | use cases with ≥ 1 class / all use cases |
| Class → code coverage | classes with a code unit / all classes |
| Unsupported artifact rate | artifacts with no requirement path / all artifacts |
| Consistency | share of passed checks (names match requirement verbs; each Q attribute has a design element; code signatures match class methods) |

### I.7 Change-impact evaluation

- Build 5 to 10 change scenarios on the demo set, each with a hand-made list of artifacts that really need to change (reference set).
- Measure precision (impacted artifacts that really needed change / all impacted) and recall (needed changes that were found / all needed).
- Expected for R1 → MFA: recall 1.0 for {UC-03, CLS-AuthenticationService, its code}; `CLS-User` may be over-reported (acceptable, lowers precision).

---

## J. Integration Timeline and Priorities

### J.1 Plan for 3 days (compressible to 2)

| When | Task | Output | Priority |
|---|---|---|---|
| **Day 1 AM** | Collect H.1 items; each student fills the component card; run each component on its own | 4 component cards; 4 sample outputs | Essential |
| Day 1 AM | Agree on Section D (IDs, the 6 core files: requirements, issues, classifications, resolutions, artifacts, trace_links) | `shared/schemas/` v1.0 | Essential |
| Day 1 PM | Create the repository structure (G.1), `shared/ids.py`, `shared/io.py`, `shared/verify.py` | repo skeleton on `integration` branch | Essential |
| Day 1 PM | Write the demo set: R1 + 10 to 15 requirements covering every issue type in I.3 | `data/demo/requirements.txt` | Essential |
| Day 1 PM | S2: run classification for the demo set on the GPU and store it in `cache/` | cached `classifications.json` | Essential |
| **Day 2 AM** | Each student writes their adapter; validate outputs against schemas | 4 adapters, contract tests green | Essential |
| Day 2 PM | Orchestrator; first full run with cache; fix ID and format mismatches | first complete run folder | Essential |
| Day 2 PM | `shared/links.py`: link rebuild, coverage, unsupported/uncovered | `trace_links.json`, `coverage_report.json` | Essential |
| **Day 3 AM** | Change flow (`apply_change.py` + S3 impact); e2e tests I.3 | `change_impact.json`; tests green | Essential |
| Day 3 AM | Fix critical integration bugs only | | Essential |
| Day 3 PM | Demo script (H.8), README "how to run", rendered diagrams | demo ready | Essential |
| Day 3 PM | Streamlit viewer, REST wrappers, eTour on top of iTrust, LLM-written resolutions | | Optional |

**If only 2 days:** merge Day 1 PM and Day 2 AM (adapters written while the schemas are agreed), skip the REST wrappers and UI, and use cached outputs for every model stage.

### J.2 Essential vs optional

| Essential | Optional |
|---|---|
| Stable IDs and versioned requirement IDs | REST APIs |
| 6 core contracts + validation | SQLite persistence |
| One orchestrator command for the demo | Web UI |
| R1 end-to-end chain and the MFA change | LLM-generated resolutions (templates are enough) |
| Coverage + unsupported/uncovered report | Constraint class in S2 |
| Cached LLM outputs | Live GPU inference during the demo |

### J.3 Risks

| Risk | Mitigation |
|---|---|
| Components use incompatible dependency versions | separate virtual environments + subprocess calls |
| GPU unavailable on demo day | cache everything on Day 1 |
| ID mismatches between stages | `shared/ids.py` only; contract tests |
| Scope creep (new features) | the essential list above; everything else is after the demo |
| Someone rewrites another student's code | ownership rules (G.2) |

---

## K. Known Limitations and Open Questions

### K.1 Unknown, must be obtained

| # | Question | Ask | Status (20 Nov) |
|---|---|---|---|
| 1 | Programming language, entry points, dependencies of S1, S3, S4 | S1, S3, S4 | S1 **answered** from S1's document and the archived code (C.1); Mac environment not measured; S3, S4 open |
| 2 | Actual input and output formats of S1, S3, S4 (one real example each) | S1, S3, S4 | S1 **answered for records and rq12 predictions** (real samples received 20 Nov); legacy format not found; S3, S4 open |
| 3 | Which issue types S1 actually detects, and whether pairwise checks (overlap, conflict) exist | S1 | **Answered**: anaphoric ambiguity only; no pairwise checks |
| 4 | Whether S1 already generates clarification questions | S1 | **Answered**: no; the S1 adapter uses templates |
| 5 | Which iTrust/eTour versions S3 uses, the model used and its reported precision/recall | S3 | Open |
| 6 | Whether S3 can link *generated* artifacts (not only benchmark artifacts) | S3 | Open |
| 7 | How S4 produces diagrams (format, tool) and code (language); whether outputs record their source requirement | S4 | Open |
| 8 | Hardware each component needs; who has GPU access during the integration | all | S1 Mac CPU; S2 GPU for Llama-8B, Mac MPS for Qwen 3B; S3, S4 open |
| 9 | Whether any component already has its own ID scheme that must be kept | all | S1: DAMIR/ReqEval IDs (`RS0-1`), kept in `extensions.raaar_id`; S1's proposed `R1` / `ISS-R1-001` scheme replaced by D.2; S3, S4 open |
| 10 | Implementation status of each component (finished, partial, prototype) | all | S1 research prototype, partial; S3, S4 open |
| 11 | Do saved RaAAR checkpoints exist (`--save_models`), so RaAAR can run on new requirements? | S1 | **None in the archives** and no new-sentence command. Still open for the Mac: run the `find` command in `LOCAL_MAC_CHECKS.txt`. Without weights and a small predict script, RaAAR cannot assess new requirements. **Future work** (K.2, 20 Nov: S1 closed with the files in hand). |
| 12 | Is a DAMIR `id` such as `RS0-1` a requirement or a pronoun? Is `position` a character offset or a token index? | S1 | **Answered**: one pronoun occurrence; `position` is a 0-based token index (punctuation as tokens; checked on 30 real records); ReqEval has none |
| 13 | Source code access for the integration (zip or repo) | S1 | **Archived copy received**; Mac commit and `git status` still needed |
| 14 | Should S1 add a small rule-based missing-information detector in its own code, or does the demo keep the labelled R1 fixture? | team | **Done for the demo (5 Dec):** R1 uses M1's rule. Issue types M1's code does not cover are filled by additional rules, labelled as such; the report must name who wrote each. Open: pronoun ambiguity on new requirements (RaAAR has no live mode); M1 may replace any integration rule with their own. Tests: 55 passed, 3 skipped (S3/S4) |
| 15 | Approval before S4: S1's document requires human approval; K.2 suggests auto-apply with `status: proposed` | team | Open; auto-apply used for now |
| 16 (new) | Mac checks: commit, installed Python/torch/transformers, own tests, legacy `cv_outputs/**/predictions.csv`, checkpoint search (commands in `LOCAL_MAC_CHECKS.txt`) | S1 | Open. **Future work** (K.2, 20 Nov: S1 closed with the files in hand). |
| 17 (new) | Does any RaAAR run predict ambiguity (`predicted = 1`) at all? The 30 sample rows are all 0 with scores 0.48 to 0.52; check the full fold-2 file (218 rows) and other runs. Needed for a demo that shows a real S1 issue | S1 | Open. **Future work** (K.2, 20 Nov: S1 closed with the files in hand). |
| 18 (new) | Encoding damage (`â€œ`) in `processed/*.jsonl`: fix in `prepare_data.py` (S1's code), or repair in the adapter? | S1 | Open; text kept as is; repaired in the adapter (`repair_text`) for now. **Future work** (K.2, 20 Nov: S1 closed with the files in hand). |

### K.2 Decisions the team must make

| Decision | Options | Suggestion |
|---|---|---|
| Owner of "Identify Missing Details" (between use cases and class diagram) | S1 (re-run issue detection on use cases) or S4 | S4 flags gaps it meets while building classes; writes them as issues with `detected_by: "S4"` |
| Constraint category | rule-based mapping in S2 vs new LLM label | rule-based for the demo |
| Diagram format | PlantUML vs Mermaid | Mermaid (renders in GitHub) unless S4 already uses PlantUML |
| Code language of skeletons | Python vs Java | whatever S4 already produces |
| Whether resolutions are applied automatically | auto vs human acceptance | auto for the demo, with `status: proposed` shown |
| **Decided 20 Nov:** S1 integration without more files from M1 | wait for Mac checks, weights and a predict script vs close with the handoff | **Closed with the handoff.** S1 runs in *saved-output mode*: the adapter reads RaAAR's saved records and predictions (`load_raaar`), and requirements without a saved prediction get `not_assessed`. Two demos: R1 (manual reference issue, shows steps 1–5 end to end) and the real DAMIR sample (shows real S1 output carried through). K.1 items 11, 16, 17 and 18 move to future work. |

### K.3 Known limitations (M2) [EXISTING]

- The classifier labels too many requirements as mixed F+Q (on PROMISE, 265 predicted for 63 true). Downstream components must not treat `mixed` as certain; use `confidence` and `needs_review`.
- Confidence takes only six values with 5 samples (0, 0.2, ..., 1) and is less well calibrated than a fine-tuned classifier with temperature scaling.
- Quotes show where the evidence is, not necessarily why the model decided.
- No constraint class, and no resolution or issue classification yet (C.2.3).
- The main model needs a GPU; the laptop models are for pipeline checks only.

### K.4 General limitations

- Without gold labels for the demo set, only S2 (benchmarks) and S3 (iTrust/eTour) have quantitative accuracy numbers; the demo shows behaviour, not accuracy.
- Embedding-based links tuned on iTrust may not transfer to generated artifacts.
- "Missing information" issues cannot be proven by quotes alone.

---

## AI ASSISTANT INSTRUCTIONS – PROJECT INTEGRATION MODE

> **You are acting as the project integration engineer.** You are not building a new system. Your job is to connect four existing student implementations into one working pipeline with the smallest correct changes.

### Rules

1. **Read this entire document first**, before opening or changing any code.
2. **This document is the reference for the target design; the source code is the truth about what exists.** When they disagree, report the difference; do not assume the document is right about existing code. Sections marked `[TBD]` are unknown; never fill them in by guessing.
3. **Inspect every uploaded file and the full repository tree** before making assumptions. List what you found.
4. **Assign every file and function to its owner** (S1, S2, S3, S4, shared). Fill or update the component cards (H.2) and the mapping table (H.4).
5. **Understand each implementation**: entry points, dependencies, input and output formats, processing logic, models and data files it needs. Run it on its own sample input if you can.
6. **Compare each implementation with Sections B to E** (architecture, components, contracts, traceability). Produce a gap table: *expected / found / gap / proposed fix*.
7. **Identify** incompatibilities, missing interfaces, duplicate functionality (H.3), ID mismatches and dependency conflicts.
8. **Preserve working code.** Put conversions in `integration/adapters/`, not inside student code. Change student code only when an adapter cannot do the job, and say why.
9. **Do not rewrite, redesign or add technologies** unless this guide lists them (F.2) or the team agrees. No new frameworks for convenience.
10. **Propose the smallest practical change** for each gap. Prefer: adapter > shared helper > small change in student code > new module.
11. **Keep IDs consistent** (D.2, E.2). Never renumber; always use versioned requirement IDs in links.
12. **Preserve traceability** from the original requirement to generated code. Every generated artifact needs `derived_from`; every link goes into `trace_links.json`.
13. **Verify change propagation**: after `apply_change.py`, the old links must be `suspect`, the impact report must list downstream artifacts, and the old version must remain in the history.
14. **Stay GitHub-compatible**: follow the directory layout (G.1) and ownership (G.2); do not touch unrelated files; do not commit model weights, tokens or large datasets.
15. **Test** each component alone, each adapter against the schemas, and the full workflow (I.1 to I.3). Use cached LLM outputs when no GPU is available, and say that you did.
16. **Explain every proposed change**: the files affected, what changes, why, and how it was tested. Show diffs for student code.
17. **Never claim** that integration, a test or a run succeeded unless you ran it and saw the result. If you could not run something, say so and give the exact command for the student to run.
18. **Ask only essential questions**, and only when the answer changes what you do (for example: which component owns "Identify Missing Details", or the real output format of a component you cannot run). Otherwise choose the suggestion in K.2, state it, and continue.

### Suggested first response when you receive this guide plus code

1. Inventory: files per component, languages, entry points, dependencies.
2. Gap table against Sections C and D.
3. List of blocking problems (IDs, formats, dependency conflicts, hardware).
4. A step plan for the next few hours that follows Section J, essential items first.
5. The essential questions (at most five).

### Facts you may rely on without re-checking (verified for M2)

- S2 entry point: `src/evident.py`; reusable core: `run_items()`; loaders in `src/data.py`; encoder via `pilot.embed()`.
- S2 output record fields: `req_id, project, text, gold, F{label,span}, Q{label,span}, attribute, explanation, samples_verified, confidence, needs_review, retrieved, plain_vote, span_agreement, samples`.
- S2 labels: F and Q independent; 7 attributes; no constraint class; no resolution generation.
- S2 main model needs a CUDA GPU; Qwen2.5-1.5B/3B-Instruct work on CPU/Apple MPS for pipeline checks.

---

## Appendix: Glossary

| Term | Meaning |
|---|---|
| F / Q | the two independent labels: functional (the system does something) and quality (how well it does it) |
| F+Q / mixed | a requirement with both labels |
| Quality attribute | type of a Q requirement (Usability, Performance, Security, Operational, Reliability, Maintainability, Legal) |
| Evidence quote | words copied verbatim from the requirement that support a label or an issue |
| Verified | the quote really is a substring of the requirement (checked by code) |
| Confidence (S2) | share of the 5 samples that passed verification and agree with the final label |
| Adapter | a small wrapper converting a component's own format into the shared contract |
| Trace link | a typed, directed edge between two objects (D.10) |
| Uncovered requirement | requirement with no downstream artifact |
| Unsupported artifact | artifact with no requirement it traces back to |
| Suspect link | link whose source requirement changed and which has not been re-confirmed |
| LOPO | leave-one-project-out evaluation (S2 benchmarks) |
