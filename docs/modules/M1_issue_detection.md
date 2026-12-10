# M1 Issue detection

| Item | Detail |
|---|---|
| Method | RaAAR: RoBERTa/SpanBERT ambiguity detector + candidate ranker + rule-based capability checker |
| Training/eval data | DAMIR (587 pronoun records), ReqEval (109) |
| Integration mode | saved-output: `s1_adapter.py` reads RaAAR records/predictions, locates each pronoun in the text, emits issues with verbatim evidence (no checkpoint for new text was available) |
| Extra detectors | the M1 missing-information rules (5, e.g. `PASSWORD_RESET_VERIFICATION`); additional rules (`integration/issue_rules.py`): vague term, untestable, number without unit, sensitive data, TBD, compound, conflict, overlap, mixed terms; each issue names its author |
| Output | `issues.json` (with evidence), `clarification_questions.json` |
| Results | rule test set (11 labelled issues): all detectors 10/11, 0 extra; the M1 rules alone 1/11. PROMISE 625: 81 flags on 60 requirements; 21 of 28 integration-rule flags judged real by one reader. Pronoun heuristic dropped (0/12 agreement with gold). |
| Tests | `unit/test_s1_adapter.py`, `unit/test_s1_real_handoff.py`, `unit/test_issue_rules.py`, `e2e/test_raaar_sample.py`, `e2e/test_s1_detectors.py` |
