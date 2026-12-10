# S1 Handoff — RaAAR requirement-issue detection component

**Inspection date (container):** 2026-11-20. **Scope:** artifacts available in this conversation. This environment **cannot access the student's live Mac project folder**. A public GitHub repository listing was visible, but its current file contents, local working-tree state, and Git HEAD were not obtainable as a checked-out repository here. Consequently, the supplied `code/` is a **byte-for-byte collection of the source files available from uploaded archives**, *not a claim that it exactly equals the current Mac checkout*.

No training was performed. No original source code, datasets, or saved outputs were modified or deleted. Small samples and available source were **copied**. The original workbook data and model weights are not included.

## 1. Code, repository, and commit

**Repository URL (previously provided by student):** <https://github.com/programador-M1/RaAAR_Research_Code_Complete>.

**Git status / current local commit:** **NOT FOUND.** Inspected `/mnt/data` and the extracted `RaAAR_Research_Code_Complete_v2.zip`, `RaAAR_RQ1_RQ2_Experiment_Upgrade.zip`, `RaAAR_Integration_Addon.zip`, `RaAAR_DAMIR_ReqEval_Evidence_Addon.zip`, and `RaAAR_Version_Study_Addon.zip` for `.git` metadata; none contained it. From the extracted project directory, `git rev-parse HEAD` returned exactly:

```text
fatal: not a git repository (or any of the parent directories): .git
```

A live Mac `git rev-parse HEAD` has **not** been executed. Do not substitute a GitHub web commit for the student's unverified local HEAD. From the actual Mac project folder, run `git rev-parse HEAD` and `git status --short` to complete this field.

**Copied code:** `S1_handoff/code/` with 21 available Python source files, as well as archived `requirements.txt` and README documents. File origin and SHA-256 prefixes are recorded in `SOURCE_INVENTORY.md`. Fixed `evidence/*.json` and `evidence/documents/*.txt` fixtures are included **only so the existing unit tests remain executable**; these are small controlled test fixtures, not training datasets. All large data, Excel workbooks, outputs, CSV annotations, and weights are excluded from `code/`.

**Archive provenance:** primary code `RaAAR_Research_Code_Complete_v2.zip`; RQ1/RQ2 upgrade `RaAAR_RQ1_RQ2_Experiment_Upgrade.zip`; other add-on scripts as enumerated in `SOURCE_INVENTORY.md`. The complete current Mac source tree has **not** been independently verified.

**Source-code files copied:**

```text
    annotation_agreement.py
    audit_datasets_evidence.py
    bootstrap_raaar_evidence.py
    dashboard.py
    evaluate_gate.py
    evaluate_results.py
    evidence_pipeline.py
    experiment_cv.py
    export_zero_shot.py
    prepare_data.py
    raaar_demo.py
    raaar_evidence.py
    raaar_version_study.py
    rq12_quick10.py
    rq12_report.py
    rq12_train.py
    rq1_baselines.py
    run_raaar_pipeline.py
    test_rq12_preflight.py
    tests/test_evidence.py
    tests/test_evidence_pipeline.py
```

## 2. One real detector-input records file

- **Source, as archived:** `/mnt/data/RaAAR_Research_Code_Complete_v2.zip::RaAAR_Research_Code_Complete/processed/train.jsonl`.
- **Extracted source inspected:** `/mnt/data/s1_work/base/RaAAR_Research_Code_Complete/processed/train.jsonl`.
- **Archive-relative path expected in project:** `processed/train.jsonl`.
- **Total physical lines:** **359**.
- **Copied sample:** `S1_handoff/records_sample.jsonl` — physical lines **1–30**, unmodified, byte-for-byte.
- **Source/rows:** DAMIR pronoun-instance records. First item `id` = `RS3-208`; 30th `id` = `RS3-251`. Each retained row has all JSON fields and the complete `candidates` array.
- **Matching note:** These 30 record identifiers and pronoun values match the first 30 rows of the selected RQ12 RoBERTa fold-2 prediction file (**30/30**). The archived `train.jsonl` reflects an **older** train/validation/test split; the RQ12 fold-2 predictions are from a **different** grouped cross-validation scheme. Shared IDs make schema integration testable, but do not imply that the files share the same split role or that they were used in the same training phase.

**Commands/operations run:** `Path.read_bytes().splitlines(keepends=True)`; copied bytes of the first 30 lines; used `json.loads` on samples to check the IDs; counted the complete source file's lines.

## 3. Real detector prediction samples

### Legacy format (`cv_outputs/.../predictions.csv`)

- **Status:** **NOT FOUND.** Searched `/mnt/data`, `RaAAR_Research_Code_Complete_v2.zip`, `RaAAR_Research_Code_Complete.zip`, and `Archive.zip` (including their extracted contents) for `cv_outputs/**/predictions.csv` with the legacy columns `prob_positive` / `predicted`.
- **Copied file:** **NOT FOUND**; no `predictions_legacy_sample.csv` is fabricated.
- The previous terminal conversations reported this path on the student's Mac; it was not physically available to copy in this container session.

### RQ12 format (real RoBERTa detection predictions)

- **Source, as archived:** `/mnt/data/Archive.zip::rq12_final_outputs/detection/roberta/seed_42/fold_2/predictions.csv`.
- **Extracted source inspected:** `/mnt/data/s1_work/predictions/rq12_final_outputs/detection/roberta/seed_42/fold_2/predictions.csv`.
- **Archive-relative original path:** `rq12_final_outputs/detection/roberta/seed_42/fold_2/predictions.csv`.
- **Total prediction CSV lines (including header):** 219; **data rows:** 218.
- **Copied sample:** `S1_handoff/predictions_rq12_sample.csv`, original header plus first 30 complete CSV rows, bytes unchanged.
- **Exact column names, in order:** `dataset, group, doc, id, pronoun, candidate, gold, score, predicted_binary, threshold`.
- **`dataset` on first 30 rows:** `damir_cv`. **Match against `records_sample.jsonl`:** 30/30 same `id` **and** `pronoun` in the same order. No fields/columns renamed or dropped.

**Commands/operations run:** opened original prediction CSV with `csv.DictReader` to inspect header; copied first 31 original physical CSV lines as bytes; compared first 30 IDs/pronouns with real JSONL records.

## 4. Saved checkpoints and new-text inference

- **Saved trained checkpoint folders and sizes:** **NOT FOUND.** Searched extracted project snapshots and `Archive.zip` for `config.json`, `pytorch_model.bin`, `model.safetensors`, `.pt`, and `.pth`; no weight file was found. Only metrics and prediction files were present among the inspected run outputs. Therefore checkpoint path/size list is empty.
- **Checkpoint-saving implementation exists:** `code/experiment_cv.py`, in `run_one` (search for `if args.save_models:`; source lines 158–159); `code/rq12_train.py` uses the same `--save_models` mechanism (source lines 241–242). This proves support for *saving* a model, **not the presence of saved weights**.
- **Checkpoint loading for prepared examples:** `code/raaar_demo.py` defines `rank_using_model(path, text, pronoun, candidates)` and accepts `--model-path`, but its CLI loads a fixed list from `evidence/example_scenarios.json`. This is not a general text-list inference CLI.
- **Plain list of NEW requirement sentences, without retraining:** **NO verified CLI found.** Examined `experiment_cv.py`, `rq12_train.py`, `raaar_demo.py`, `run_raaar_pipeline.py`, and their argument parsers; none advertises an arbitrary new-requirement-list option. **Exact runnable command:** NOT FOUND. A new inference wrapper and a real saved checkpoint would be required; do not confuse saved CSV predictions with model weights.

On the student's Mac, check for checkpoint folders with:

```bash
find . -type f \( -name pytorch_model.bin -o -name model.safetensors -o -name '*.pt' -o -name '*.pth' \) -print
```

## 5. Meaning of fields, grounded in `prepare_data.py`

### `id`

**DAMIR:** code groups workbook candidate rows by `(Id, Context, Pronoun, Position)` and writes `id` from the original DAMIR `Id` column. Thus an output JSONL record represents a **target pronoun occurrence and its candidate antecedents in a requirement context**, *not necessarily a unique requirement sentence*. Two records **can** share identical `context`. In the available processed DAMIR file, 587 records have 562 distinct context strings (repeated-text groups present); for example `RS3-235a` and `RS3-235b` share a context. These count observations are from the archived processed file, not a general guarantee about IDs.

**ReqEval:** `id` is taken from the `ID` column of the `Detection` worksheet, and candidate rows are joined on the same `ID`; two rows can also share a context. The inspected ReqEval file has 109 records and 98 distinct context strings.

**Exact code lines creating `id` for DAMIR and ReqEval (unchanged excerpts):**

`prepare_data.py:26–33`

```python
        key = (norm(row['Id']), norm(row['Context']), norm(row['Pronoun']), norm(row['Position']))
        groups[key].append({'text': norm(row['Candidate Antecedent']), 'label': norm(row['ResolvedAs']).lower()})
    examples = []
    for (ident, context, pronoun, position), candidates in groups.items():
        labels = [c['label'] for c in candidates]
        label = 1 if labels and all(x == 'inconclusive' for x in labels) else (0 if 'correct' in labels else None)
        examples.append({'id': ident, 'context': context, 'pronoun': pronoun, 'position': position,
                         'source': 'DAMIR', 'candidates': candidates, 'ambiguity_label': label})
```

`prepare_data.py:42–49`

```python
    for row in sheet_rows(path, 'Detection'):
        ident = norm(row['ID'])
        label = norm(row['DetectedAs']).upper()
        if label not in {'AMBIGUOUS', 'UNAMBIGUOUS'}: raise ValueError((ident, label))
        examples.append({'id': ident, 'context': norm(row['Context(cj)']),
                         'pronoun': norm(row['Pronoun (pj)']), 'position': None,
                         'source': 'ReqEval', 'candidates': candidates[ident],
                         'ambiguity_label': int(label == 'AMBIGUOUS')})
```

### `position`

- **Creation, exact source lines:** `prepare_data.py:26` takes `norm(row['Position'])`; `prepare_data.py:32–33` copies that value into the JSONL record. ReqEval uses `position: None` at lines 46–49.
- **Observed type/value:** DAMIR stores `position` as a **string** (RS3-208=`54`; RS3-209=`11`; RS3-210=`40`); ReqEval uses JSON `null` for this field.
- **Character offset vs token index:** **NOT FOUND / undetermined.** `prepare_data.py` does **not** calculate or decode the position; it directly copies the workbook's `Position` field. It uses `norm()` (a whitespace normalization), **not a tokenizer or token split to derive that field**. A later model tokenizer tokenizes `context` for training, but it is not the source of `position`.
- **Index base (0 or 1):** **NOT FOUND / undetermined** in the inspected preparation and model code. Do not have the integration interpret position as a character offset without checking DAMIR source annotation documentation.

### `source`

A **dataset identifier** assigned in `prepare_data.py`, not a requirement-document path: actual values `DAMIR` and `ReqEval` (case-sensitive). See `prepare_data.py:32–33` and `:46–49`.

### `ambiguity_label`

- DAMIR derivation in `prepare_data.py:30–33`: `1` when all candidate labels equal `inconclusive`; `0` when any label equals `correct`; otherwise `null` (`None` in Python). It is a **derived heuristic**, not a direct copy of a DAMIR detection field.
- ReqEval in `prepare_data.py:44–49`: `1` for `DetectedAs == 'AMBIGUOUS'`, `0` for `UNAMBIGUOUS`; unexpected original values raise an exception.
- **Actual values observed:** `0`, `1`, and `null` in DAMIR (`0`: 297; `1`: 267; `null`: 23). ReqEval: only `0` (47) and `1` (62).
- **Model use:** `rq12_train.py:46–50` excludes unlabeled detection instances and puts `ambiguity_label` into the training/evaluation `label`. `rq12_train.py:36–38` builds a composite group ID from dataset, `id`, `position`, pronoun, and a context hash; this is not the original workbook `id`.

## 6. Environment and existing code tests

**Important environment distinction:** The live `roberta-research` Conda environment on the student's Mac was **not accessible** in this container. The following values were obtained by **actually running Python in the current execution container** (not on the Mac):

```text
python: 3.13.5 (main, Jul 15 2026, 20:25:40) [GCC 14.2.0]
torch: 2.10.0+cpu
transformers: NOT FOUND (ModuleNotFoundError: No module named 'transformers')
```

**Mac `roberta-research` versions from direct execution:** **NOT FOUND**. Its archived `requirements.txt` declares *target dependencies* (`torch==2.2.2`, `transformers==4.40.2`) but declaration is not an installed-version measurement.

**Tests actually run** in the extracted base project:

```bash
cd /mnt/data/s1_work/base/RaAAR_Research_Code_Complete
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -v
```

**Exact captured output:**

```text
test_four_conditions (test_evidence.EvidenceTests.test_four_conditions) ... ok
test_low_confidence_abstains (test_evidence.EvidenceTests.test_low_confidence_abstains) ... ok
test_non_authoritative_not_support (test_evidence.EvidenceTests.test_non_authoritative_not_support) ... ok
test_extraction_polarity (test_evidence_pipeline.DocumentEvidenceTests.test_extraction_polarity) ... ok
test_five_scenarios (test_evidence_pipeline.DocumentEvidenceTests.test_five_scenarios) ... ok

----------------------------------------------------------------------
Ran 5 tests in 0.006s

OK
```

**Summary:** `Ran 5 tests in 0.006s`; **OK** (5 passed, 0 failed, 0 errors). Two of these unittest methods loop over multiple evidence scenarios; five is the actual number of discovered unittest methods. This confirms these archived prototype tests pass under the current container's Python, not that model-training code was tested or that the current Mac checkout is identical.

**On the student's Mac, run (to fill the missing environment field):**

```bash
conda activate roberta-research
unalias python 2>/dev/null
python -c 'import sys,torch,transformers; print("python:",sys.version); print("torch:",torch.__version__); print("transformers:",transformers.__version__)'
python -m unittest discover -s tests -v
```

## 7. Missing information / inconsistency / overlap / conflict / clarification questions

The following yes/no answers refer to **issues BETWEEN natural-language requirements**, as M1's broader role describes them. They do **not** count a candidate's missing evidence as a verified omission from a requirements specification.

| Capability | Found? | Inspection-backed explanation |
|---|---|---|
| Detect missing information **in requirements** | **No** | **NOT FOUND** in inspected `prepare_data.py`, `rq12_train.py`, `experiment_cv.py`, `raaar_evidence.py`, `evidence_pipeline.py`, and `run_raaar_pipeline.py`. `raaar_evidence.py::analyze_evidence` does detect **missing supporting domain evidence**, which is narrower and not requirements completeness detection. |
| Detect inconsistency **between requirements** | **No** | **NOT FOUND** inter-requirement consistency comparison or cross-requirement inconsistency classifier in inspected scripts. `raaar_evidence.py::analyze_evidence` detects contradictory **structured claims** for a candidate/capability/version, not inconsistency between two requirement statements. |
| Detect overlapping requirements | **No** | **NOT FOUND** overlap/redundancy detector or pairwise semantic similarity check in inspected project source. |
| Detect conflicting requirements | **No** | **NOT FOUND** cross-requirement conflict detector. The prototype's `raaar_evidence.py::analyze_evidence` can flag opposing supporting/refuting **domain evidence**, not all requirement conflicts. |
| Generate clarification questions | **No** | **NOT FOUND** clarification-question generator. `raaar_evidence.py::gate` and `evidence_pipeline.py::run` can return `human_review` and a reason; they do not compose a question to ask stakeholders. |

**Narrow existing capabilities, yes:** anaphoric ambiguity detection (`rq12_train.py::rows_for` and training/inference flow); antecedent ranking (`rq12_train.py::ranking_predictions`); structured domain-evidence missing/outdated/contradictory checks (`raaar_evidence.py::analyze_evidence`); rule-based source extraction (`evidence_pipeline.py::extract_claims`); review-vs-resolve decision (`raaar_evidence.py::gate`). These do not establish complete coverage of M1's broad issue taxonomy.

---

## Commands executed / copy verification

These operations were actually performed in this session, against the archived files:

```text
zipfile.ZipFile(...).extractall(...)                 # unpack uploaded copies into s1_work/
find /mnt/data -type d -name .git                    # no local .git found
git rev-parse HEAD                                    # failed: not a git repository
python -c 'import sys,torch; ...'                    # recorded container versions
python -m unittest discover -s tests -v             # 5 tests, OK
Python read_bytes, csv.DictReader, json.loads       # first 30 JSONL lines, first 30 prediction rows, matching IDs
find /mnt/data/s1_work -type f ...                  # weights / config checkpoint search, none found
```

**Preservation:** records/prediction sample content is not rewritten by serializers; both are literal byte slices of their originals. `SOURCE_INVENTORY.md` preserves exact source origins. No model training, source changes, or deletion occurred.
