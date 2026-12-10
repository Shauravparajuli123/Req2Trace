# M1: Missing Information Detector

A **rule-based starting prototype** for finding potentially incomplete details in natural-language software requirements. It is **not an AI model** and does **not** claim to detect all missing information. Human review is mandatory. It adds functionality separately from the RaAAR anaphoric ambiguity work.

## Run on Mac

```bash
conda activate roberta-research
cd ~/Desktop/Research/RaAAR_Research_Code_Complete
# Copy the three files into your project first; then:
python missing_information_detector.py --input requirements_demo.txt --output results/missing_information_issues.json
python -m unittest -v test_missing_information_detector.py
```

## Inputs

- Text: one requirement per line, e.g., `R1: The system shall allow users to reset their password.`
- JSON: a list of requirement objects with `id` and `text`, or an object with `requirements` list.
- JSONL: one object containing `id` and `text` per line.

## Outputs

A JSON list of *potential* issues with `issue_id`, normalized `requirement_id` such as `REQ-0001@v1`, `issue_type`, `rule_id`, exact evidence quote and offsets, explanation, clarification question, `source=m1_rule_based_detector`, and `status=needs_review`.

## Currently supported heuristics

1. Password reset without an explicit identity-verification mechanism.
2. Notification/alert requirements without an explicit trigger.
3. Notification/alert requirements without an explicit recipient.
4. Notification/alert requirements without an explicit delivery channel.
5. Sending/delivering a report without an explicit recipient.

**Caveats:** This checks only whether certain details appear in the *same text*. A requirement may legitimately defer details to another requirement or policy. Words such as “notify” or “report” may need domain-specific refinements. Do not report these flags as confirmed defects or as results of RoBERTa/SpanBERT.

## For the team integration

```python
from missing_information_detector import detect_missing_information
requirements = [{"id": "REQ-0001@v1", "text": "The system shall allow users to reset their password."}]
issues = detect_missing_information(requirements)
```

The API returns ordinary dictionaries. Integration should map keys to its existing issue contract as necessary and retain the output source to distinguish rule-based findings from model predictions or manually authored fixtures.
