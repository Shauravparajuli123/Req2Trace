"""Run: python -m unittest -v test_missing_information_detector.py"""
import unittest
from missing_information_detector import detect_missing_information, normalize_id, read_requirements
from pathlib import Path
import tempfile


class MissingInformationDetectorTests(unittest.TestCase):
    def scan(self, text):
        return detect_missing_information([{"id": "R1", "text": text}])

    def test_password_reset_missing_verification(self):
        issues = self.scan("The system shall allow users to reset their password.")
        self.assertEqual([i["rule_id"] for i in issues], ["PASSWORD_RESET_VERIFICATION"])
        self.assertEqual(issues[0]["requirement_id"], "REQ-0001@v1")
        self.assertEqual(issues[0]["evidence"]["quote"], "reset their password")

    def test_password_reset_with_verification(self):
        issues = self.scan("Users may reset their password after identity verification by MFA.")
        self.assertEqual(issues, [])

    def test_notification_with_missing_details(self):
        issues = self.scan("The system shall notify users.")
        self.assertEqual({i["rule_id"] for i in issues},
                         {"NOTIFICATION_TRIGGER", "NOTIFICATION_CHANNEL"})

    def test_notification_with_explicit_details(self):
        issues = self.scan("The system shall notify users by email when a password is changed.")
        self.assertEqual(issues, [])

    def test_report_missing_recipient(self):
        issues = self.scan("The system shall send a monthly report.")
        self.assertEqual([i["rule_id"] for i in issues], ["REPORT_RECIPIENT"])

    def test_demo_report_has_recipient(self):
        issues = self.scan("The system shall send the monthly report to the manager after it is approved.")
        self.assertEqual(issues, [])

    def test_evidence_exact_substring(self):
        text = "The system shall notify users."
        for issue in self.scan(text):
            span = issue["evidence"]
            self.assertEqual(text[span["start"]:span["end"]], span["quote"])

    def test_txt_loader(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "requirements.txt"
            p.write_text("R1: Reset passwords.\nR2: Send reports.\n", encoding="utf-8")
            records = read_requirements(p)
        self.assertEqual([r["id"] for r in records], ["REQ-0001@v1", "REQ-0002@v1"])

    def test_preserve_version(self):
        self.assertEqual(normalize_id("REQ-0001@v2"), "REQ-0001@v2")


if __name__ == "__main__":
    unittest.main()
