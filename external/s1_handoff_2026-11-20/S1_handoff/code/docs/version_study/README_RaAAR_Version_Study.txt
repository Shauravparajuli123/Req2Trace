RaAAR versioned-domain-evidence study add-on
============================================

Copy raaar_version_study.py to your existing RaAAR_Research_Code_Complete folder.
Do not overwrite experiment_cv.py, processed/, cv_outputs/, or existing evidence work.

1. Activate Python environment and go into the project folder:
   conda activate roberta-research
   unalias python 2>/dev/null
   cd ~/Desktop/Research/RaAAR_Research_Code_Complete

2. Prepare a worksheet with FIVE DAMIR and FIVE ReqEval instances:
   python raaar_version_study.py --mode init --per-dataset 5

3. Open evidence/version_study_review.csv in a spreadsheet editor.
   Review actual pronoun context and candidate choices. For each meaningful row:
   - keep an original candidate (you can change to another listed candidate)
   - enter capability from: measure_temperature, send_data,
     display_data, activate_alarm
   - write domain_claim_basis explaining why it relates to this instance
   - set approved=yes only when it is actually meaningful
   - leave approved=no when no available predicate fits; do NOT force an
     irrelevant capability onto the actual requirement.

   IMPORTANT: Most DAMIR/ReqEval records need additional domain-specific
   predicates and extraction rules. This script's four built-in predicates
   support a narrow technical demonstration, not arbitrary specification text.
   Do not use the resulting scenario counts to assert that real missing,
   outdated, or contradictory documentation was found in the original datasets.

4. Generate controlled versioned document conditions for APPROVED instances:
   python raaar_version_study.py --mode build

5. Check all conditions with the existing evidence checker:
   python raaar_version_study.py --mode evaluate

6. Open the per-scenario results:
   open evidence/version_study_run1/evidence_results.csv

The generated versions are RESEARCHER-CONSTRUCTED SCENARIOS linked to actual
DAMIR/ReqEval requirement IDs. They are NOT historical versions obtained from
the original data. For authentic claims, first locate actual source documents,
and record scope, authority, revision history and provenance.

What this study does NOT do:
- It does not train or infer RoBERTa/SpanBERT antecedents.
- It does not automatically derive domain capability from arbitrary context.
- It does not establish real-world presence/absence of facts.
- It does not complete independent annotation or risk–coverage evaluation.

For a full RaAAR study, continue by extending the domain predicate extractor,
independent annotation, joining genuine model ranking predictions, developing
and calibrating a selective decision gate, and evaluating held-out instances.
