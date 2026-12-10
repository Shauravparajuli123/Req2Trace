"""M1: rule-based missing-information detector for software requirements.

No AI model, training, Internet, or third-party packages required.
Outputs potential missing details for human review, not proven defects.

Usage:
    python missing_information_detector.py --input requirements_demo.txt
    python missing_information_detector.py --input requirements_demo.txt --output results/issues.json

For integration:
    from missing_information_detector import detect_missing_information
    issues = detect_missing_information([{"id": "REQ-0001@v1", "text": "..."}])
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


# These domain checks are examples, not universal requirements standards.
# Change or add rules only after agreement with your requirements stakeholders.
PASSWORD_RESET = re.compile(
    r"\b(?:reset|recover|restore)\s+(?:(?:the|their|its|her|your|a|an|user'?s|users')\s+)?passwords?\b",
    re.IGNORECASE,
)
IDENTITY_CHECK = re.compile(
    r"\b(?:verif\w*|authenticat\w*|identit\w*|mfa|multi[- ]factor|two[- ]factor|otp|one[- ]time|"
    r"security questions?|reset links?|email confirmation|sms codes?)\b",
    re.IGNORECASE,
)

NOTIFY = re.compile(r"\b(?:notif(?:y|ies|ied|ication|ications)|alerts?)\b", re.IGNORECASE)
TRIGGER = re.compile(
    r"\b(?:when|whenever|after|before|upon|if|once|following|in response to|on occurrence of)\b",
    re.IGNORECASE,
)
CHANNEL = re.compile(
    r"\b(?:email|e-mail|sms|text message|push notification|in[- ]app|telephone|phone|dashboard|web portal)\b",
    re.IGNORECASE,
)
RECIPIENT = re.compile(
    r"\b(?:notify|alert)\s+(?:the\s+)?(?:users?|customers?|administrators?|admins?|managers?|"
    r"operators?|staff|employees?|patients?|owners?|subscribers?)\b|"
    r"\bto\s+(?:the\s+)?(?:users?|customers?|administrators?|admins?|managers?|operators?|"
    r"staff|employees?|patients?|owners?|subscribers?)\b",
    re.IGNORECASE,
)
REPORT_SEND = re.compile(r"\b(?:send|deliver|email)\b.{0,90}\breports?\b", re.IGNORECASE)
REPORT_RECIPIENT = re.compile(r"\bto\s+(?:the\s+)?\w+", re.IGNORECASE)

ID_LINE = re.compile(
    r"^\s*(?P<id>(?:R\d+|REQ-\d+)(?:@v\d+)?)\s*(?::|->)\s*(?P<text>.+?)\s*$",
    re.IGNORECASE,
)


def normalize_id(raw_id: str) -> str:
    """Map R1 -> REQ-0001@v1; preserve REQ-0001@v2 IDs."""
    raw_id = raw_id.strip()
    simple = re.fullmatch(r"R(\d+)(?:@v(\d+))?", raw_id, re.IGNORECASE)
    if simple:
        return f"REQ-{int(simple.group(1)):04d}@v{simple.group(2) or '1'}"
    req = re.fullmatch(r"REQ-(\d+)(?:@v(\d+))?", raw_id, re.IGNORECASE)
    if req:
        return f"REQ-{int(req.group(1)):04d}@v{req.group(2) or '1'}"
    return raw_id


def read_requirements(path: Path) -> list[dict[str, str]]:
    """Read one requirement per nonempty line: R1: text or plain text.

    JSON/JSONL is also supported using 'text' or 'requirement' fields.
    """
    suffix = path.suffix.lower()
    if suffix == ".json":
        obj = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(obj, dict):
            obj = obj.get("requirements", [])
        if not isinstance(obj, list):
            raise ValueError("JSON input must be a list or an object with 'requirements' list")
        raw = obj
    elif suffix == ".jsonl":
        raw = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    else:
        raw = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            match = ID_LINE.match(line)
            if match:
                raw.append({"id": match.group("id"), "text": match.group("text")})
            else:
                raw.append({"id": f"R{len(raw) + 1}", "text": line})

    results = []
    for i, value in enumerate(raw, start=1):
        if isinstance(value, str):
            value = {"id": f"R{i}", "text": value}
        if not isinstance(value, dict):
            raise ValueError(f"Requirement {i} must be a string or object")
        text = value.get("text", value.get("requirement", ""))
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"Requirement {i} has no nonempty 'text' field")
        source_id = str(value.get("id", value.get("requirement_id", f"R{i}")))
        results.append({"id": normalize_id(source_id), "original_id": source_id, "text": text})
    return results


def detect_missing_information(requirements: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return candidates for human review; don't infer undocumented facts."""
    issues: list[dict[str, Any]] = []

    def add_issue(record: dict, rule_id: str, match: re.Match, explanation: str, question: str) -> None:
        text = record["text"]
        issues.append({
            "issue_id": f"ISS-{len(issues) + 1:04d}",
            "requirement_id": record["id"],
            "original_requirement_id": record.get("original_id", record["id"]),
            "issue_type": "missing_information",
            "rule_id": rule_id,
            "evidence": {
                "quote": text[match.start():match.end()],
                "start": match.start(),
                "end": match.end(),
                "verified": True,
            },
            "explanation": explanation,
            "clarification_question": question,
            "source": "m1_rule_based_detector",
            "status": "needs_review",
        })

    for i, raw in enumerate(requirements, start=1):
        text = raw.get("text", raw.get("requirement", ""))
        if not isinstance(text, str) or not text.strip():
            continue
        record = {
            "id": normalize_id(str(raw.get("id", raw.get("requirement_id", f"R{i}")))),
            "original_id": str(raw.get("original_id", raw.get("id", f"R{i}"))),
            "text": text,
        }

        password = PASSWORD_RESET.search(text)
        if password and not IDENTITY_CHECK.search(text):
            add_issue(
                record, "PASSWORD_RESET_VERIFICATION", password,
                "The password-reset requirement does not specify an identity-verification mechanism. "
                "Confirm whether that detail must be included in this requirement or elsewhere.",
                "How should the system verify the user's identity before resetting a password "
                "(for example, a reset link or MFA)?",
            )

        notify = NOTIFY.search(text)
        if notify:
            if not TRIGGER.search(text):
                add_issue(record, "NOTIFICATION_TRIGGER", notify,
                          "No triggering event is stated for the notification or alert.",
                          "When should the system send this notification or alert?")
            if not RECIPIENT.search(text):
                add_issue(record, "NOTIFICATION_RECIPIENT", notify,
                          "The intended notification recipient is not explicit.",
                          "Who should receive this notification or alert?")
            if not CHANNEL.search(text):
                add_issue(record, "NOTIFICATION_CHANNEL", notify,
                          "The delivery channel is not stated. Confirm whether it is required here.",
                          "Should the notification be delivered by email, SMS, in-app message, or another channel?")

        report = REPORT_SEND.search(text)
        if report and not REPORT_RECIPIENT.search(text):
            add_issue(record, "REPORT_RECIPIENT", report,
                      "A report is sent or delivered without an explicit recipient.",
                      "Who should receive the report?")

    return issues


def main() -> None:
    parser = argparse.ArgumentParser(description="M1 rule-based requirements missing-information checks")
    parser.add_argument("--input", required=True, type=Path, help="Requirements .txt, .json, or .jsonl")
    parser.add_argument("--output", type=Path, default=Path("missing_information_issues.json"))
    args = parser.parse_args()

    records = read_requirements(args.input)
    issues = detect_missing_information(records)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(issues, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Requirements checked: {len(records)}")
    print(f"Potential missing-information issues: {len(issues)}")
    for item in issues:
        print(f"{item['issue_id']} | {item['requirement_id']} | {item['rule_id']}")
        print(f"  Evidence: {item['evidence']['quote']!r}")
        print(f"  Question: {item['clarification_question']}")
    print(f"JSON report: {args.output}")
    print("NOTE: Rule-based suggestions require human validation; no ML model was run.")


if __name__ == "__main__":
    main()
