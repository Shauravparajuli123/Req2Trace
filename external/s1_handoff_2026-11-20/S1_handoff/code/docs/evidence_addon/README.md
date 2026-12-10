# RaAAR: DAMIR + ReqEval evidence batch audit

This add-on **does not touch training or model files**. It reads the existing
`processed/damir_all.jsonl` and `processed/reqeval_test.jsonl`, generating a row
for each distinct pronoun example. To identify missing / outdated / conflicting
domain knowledge, it requires **source-linked project evidence** assigned to
each example; those facts are not part of the original datasets.

## Installation

Copy `audit_datasets_evidence.py` into your existing RaAAR project directory.
Keep the existing `evidence_pipeline.py` and `raaar_evidence.py` from v2.
If absent, add them from the version-2 ZIP. Do not replace `experiment_cv.py`
or any trained checkpoints.

## First run

```bash
cd ~/Desktop/Research/RaAAR_Research_Code_Complete
conda activate roberta-research
unalias python 2>/dev/null
python audit_datasets_evidence.py --init
```

This creates `evidence/dataset_evidence_annotations.csv` with **one row per
DAMIR/ReqEval pronoun**. It will refuse to overwrite annotations if run again.
Fill evidence-related columns for examples with sourced documentation:

- `candidate`: Copy **one** of the exact candidate phrases from `candidate_options`.
- `capability`: One of `measure_temperature`, `send_data`, `display_data`, `activate_alarm` (extend `CAPABILITY_PATTERNS` in `evidence_pipeline.py` for your domains).
- `target_version`: Project version (e.g. `2.0`).
- `manifest`: Relative manifest path, e.g. `evidence/my_project_docs.json`.
- `evidence_origin`: `authentic` or `synthetic`.
- `linguistic_score`: Optional genuine candidate-resolution score. Leave blank to abstain, never invent a score.

Add a document manifest and text files with **explicit per-requirement scope**:

```json
{
  "requirement_keys": ["ReqEval:library#02"],
  "documents": [
    {"source_id": "SPEC-A", "path": "documents/spec_a.txt", "valid_versions": ["2.0"], "authority": "authoritative"},
    {"source_id": "SPEC-B", "path": "documents/spec_b.txt", "valid_versions": ["2.0"], "authority": "authoritative"}
  ]
}
```

The manifest path is relative to `evidence/`, so the two files above reside
at `evidence/documents/spec_a.txt` and `evidence/documents/spec_b.txt`.

The restricted text parser detects only a few explicit patterns, such as
`The sensor measures temperature` / `The sensor does not measure temperature`.
For other domains, expand the patterns or annotate claims and validate them
before interpreting outcomes. An unmatched passage alone is **not proof of a
missing project fact**.

## Run the batch audit

```bash
python audit_datasets_evidence.py
```

Outputs:
- `results/damir_reqeval_evidence_audit.csv`
- `results/damir_reqeval_evidence_audit.summary.json`

Statuses include `supported`, `missing`, `outdated`, `contradictory`, `refuted`
and `not_assessed`. `not_assessed` means the evidence requirement is not met.
`missing` only applies within the specifically declared, inspected document
corpus; it is not a claim about every possible project document.

## Important limits

- The actual DAMIR/ReqEval spreadsheets contain no verified versioned evidence
  collection. The script can automatically **cover all their pronoun records**,
  but cannot truthfully classify all records without corresponding documents.
- Synthetic examples must not be presented as real dataset findings.
- Current batch audit checks **one selected candidate per pronoun record**.
  Full antecedent ranking and model score export require a separate integration.
- Requires a verified applicable corpus and an extraction method that recognizes
  domain terminology. This rule-based extractor cannot handle arbitrary SRS prose.
- `linguistic_score` is a real trained *resolution* score if provided, not the
  ambiguity-detection probability. Without it the decision is human review.
