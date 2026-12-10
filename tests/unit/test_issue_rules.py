"""integration/issue_rules.py (additional rules) on sentences that are NOT in data/s1_testset/.

Negative cases come from false alarms seen on PROMISE and DAMIR on 5 Dec 2026, so the fixes stay fixed.
"""
from integration import issue_rules as R


def rules(text):
    return [i["extensions"]["rule"] for i in R.detect([{"ref": "REQ-0001@v1", "text": text}])]


def quotes(text, rule):
    return [q["quote"] for i in R.detect([{"ref": "REQ-0001@v1", "text": text}])
            if i["extensions"]["rule"] == rule for q in i["quotes"]]


# ---- vague words / untestable ----
def test_vague_word_flagged_and_quoted():
    assert quotes("The checkout page shall be user-friendly.", "vague_term") == ["user-friendly"]
    assert quotes("Reports shall be generated quickly.", "vague_term") == ["quickly"]


def test_vague_word_with_a_target_in_the_requirement_is_not_flagged():
    assert rules("The interface shall be fast. Pages shall load within 2 seconds.") == []
    assert rules("The product shall be intuitive. Nine out of ten users shall finish the task.") == []


def test_quality_word_only_as_a_requirement_statement():
    assert quotes("The payment service shall be highly reliable.", "untestable") == ["highly reliable"]
    assert rules("The estimator shall search for available recycled parts.") == []          # adjective
    assert rules("The report is generated when daily sales data is available.") == []       # not "shall be"
    assert rules("The product shall be available for distribution on CD.") == []           # "available for"


# ---- missing information ----
def test_number_without_unit():
    i = R.detect([{"ref": "REQ-0001@v1", "text": "The session timeout shall be 30."}])
    assert [x["extensions"]["rule"] for x in i] == ["number_no_unit"]
    assert i[0]["missing_item"] == "the unit of the session timeout"


def test_numbers_that_are_not_quantities_are_not_flagged():
    for t in ["The product must support Mozilla Firefox 1.0 and above.",
              "The system shall run on Windows 2000.",
              "The search radius shall be between 1 and 30 miles.",
              "The search shall include (1) the case number and (2) the date.",
              "The stability analysis shall follow section 4.3.3.3.",
              "The environment shall be derived from NASA technical memorandum 4527.",
              "Passwords shall have at least 8 characters."]:
        assert "number_no_unit" not in rules(t), t


def test_sensitive_data_without_protection():
    assert "sensitive_data" in rules("The system shall store the patient's medical records.")
    assert "sensitive_data" not in rules("The system shall store medical records encrypted with AES-256.")


def test_tbd():
    assert "tbd" in rules("The backup interval shall be TBD.")


# ---- compound ----
def test_compound_two_actions():
    assert quotes("The clerk shall print invoices and archive paid orders.", "compound") == \
        ["print invoices and archive paid orders"]


def test_list_of_nouns_is_not_compound():
    assert rules("The system shall record the date and the amount of each payment.") == []


# ---- pairwise ----
def two(a, b):
    return R.detect([{"ref": "REQ-0001@v1", "text": a}, {"ref": "REQ-0002@v1", "text": b}])


def test_conflicting_values():
    i = two("Backups shall be kept for 30 days.", "Backups shall be kept for 90 days.")
    assert [x["extensions"]["rule"] for x in i] == ["conflict"]
    assert [q["quote"] for q in i[0]["quotes"]] == ["for 30 days", "for 90 days"]


def test_shall_vs_shall_not():
    i = two("Guests shall export the member list.", "Guests shall not export the member list.")
    assert [x["issue_type"] for x in i] == ["conflict"]


def test_overlap_is_containment_with_synonyms():
    i = two("Managers shall edit the project budget.", "A manager shall modify the project budget at any time.")
    assert [x["issue_type"] for x in i] == ["overlap"]


def test_parallel_requirements_are_not_overlap():
    assert two("The user shall view the facility ratings.", "The user shall save the facility ratings.") == []
    assert two("The player shall place ships horizontally on the grid.",
               "The player shall place ships vertically on the grid.") == []


def test_mixed_terms():
    i = two("Each vendor shall upload a price list.", "A supplier shall confirm each order.")
    assert [x["issue_type"] for x in i] == ["inconsistency"]


def test_every_issue_is_labelled_as_integration_work():
    i = two("The page shall be simple and the session timeout shall be 30.", "The page shall not be simple.")
    assert i and all(x["extensions"]["author"] == "integration" and x["method"].endswith("(integration)") for x in i)


def test_dimensions_and_grouped_thousands_are_not_flagged():
    assert rules("Pages shall display at 800x600 and higher.") == []
    assert rules("The average number of records per day shall be 50 000.") == []
