# Requirements-to-traceability report: `final1`

Generated from the shared JSON files of this run folder. Diagrams: `artifacts/diagrams/*.puml`; code: `artifacts/code/`.

## Components in this run

| Step | File | Produced by / method | Items |
|---|---|---|---|
| M1 issues | issues.json | S1+S2 | 1 |
| M2 classification | classifications.json | S2 | 2 |
| M2 resolutions | resolutions.json | S2 | 1 |
| M4 design + code | use_cases.json | S4 | 2 |
| M3 traceability | coverage_report.json | S3 | 1 |
| M3 change impact | change_impact.json | S3 | 1 |
| S2 model | classifications.json | EVIDENT-RC · Qwen/Qwen2.5-3B-Instruct |  |
| S4 model | artifact_evaluation.json | req2code condition B · qwen2.5:7b-instruct | 5 LLM calls |
| S3 method | coverage_report.json | M3 DoCIT adapter, live no-context TF-IDF over code files; candidates for human … | 4 inferred links |

## Requirements and versions

A refinement or change always creates a new version; old versions stay as superseded.

| Requirement version | Status | Text | Classification |
|---|---|---|---|
| REQ-0001@v1 | superseded | The system shall allow users to reset their password. | functional |
| REQ-0002@v1 | active | The system shall send the monthly report to the manager after it is approved. | functional |
| REQ-0001@v2 | superseded | The system shall allow users to reset their password. How the user's identity is verified before a password r… | – |
| REQ-0001@v3 | active | The system shall allow users to reset their password using MFA. | – |

## Issues, evidence and resolutions

| Issue | Requirement | Type · attribute | Evidence (verbatim) | Resolution | Question | By |
|---|---|---|---|---|---|---|
| ISS-0001 | REQ-0001@v1 | missing_information · Security | "reset their password" | RES-0001 (add_detail) | How should the system verify the user's identity before resetting a p… | S1 · rule:PASSWORD_RESET_VERIFICATION |

## Full trace chains

Requirement → issue → evidence → resolution → refined version → use case → classes → code; ⇒ = next version of the same requirement. Built only from trace_links.json and the objects' own references.

- `REQ-0001@v1 → ISS-0001 → EVD-0001 ("reset their password") → RES-0001 ⇒ REQ-0001@v2 → UC-02 → CLS-User → {CODE-src/model.py, CODE-src/java/User.java} ⇒ [CHG-0001] REQ-0001@v3 (artifacts not regenerated yet: see change impact)`
- `REQ-0002@v1 → UC-01`

## Trace matrix

| Requirement version | Use cases | Classes | Code | S3 candidate links (score) |
|---|---|---|---|---|
| REQ-0002@v1 | UC-01 Send Monthly Report | – | – | CODE-src/java/Manager.java (1.0), CODE-src/model.py (0.3221) |
| REQ-0001@v2 | UC-02 Reset Password | User | CODE-src/java/User.java, CODE-src/model.py | CODE-src/java/User.java (1.0), CODE-src/model.py (0.7549) |
| REQ-0001@v3 | – | – | – | – |

## Coverage and unsupported artifacts (M3)

| Measure | Value |
|---|---|
| Requirements covered | 2 of 2 |
| Uncovered requirements | none |
| Unsupported artifacts | none |
| coverage req_to_use_case | 100% |
| coverage use_case_to_class | 50% |
| coverage class_to_code | 100% |
| check s3_top_code_matches_s4_chain REQ-0001@v2 | passed · S3 top code CODE-src/java/User.java (1.0); S4 chain reaches ['CODE-src/java/User.java', 'CODE-src/model.py'] |
| check s3_top_code_matches_s4_chain REQ-0002@v1 | passed · S3 top code CODE-src/java/Manager.java (1.0); S4 chain reaches ['CODE-src/java/Manager.java', 'CODE-src/model.py'] |
| check no_broken_references | passed |

## Design and code consistency (M4)

| Check | Result |
|---|---|
| python_compiles | passed |
| java_compiles | passed |
| classes_missing_in_code | passed |
| classes_missing_in_diagram | passed |
| attribute_mismatches | passed · 0 found |
| method_mismatches | passed · 0 found |
| use_cases_without_actor | passed · 0 found |
| use_cases_without_method | FAILED · 1 found |
| actors_without_use_case | passed · 0 found |
| relations_to_unknown_class | passed · 0 found |

## Change impact CHG-0001

REQ-0001@v2 → REQ-0001@v3: "The system shall allow users to reset their password using MFA.". 9 links marked suspect.

| Artifact | Type | Impact | Score | Path | Reason |
|---|---|---|---|---|---|
| CODE-src/java/User.java | code | may_require_change | 1.00 | REQ-0001@v2 → CODE-src/java/User.java | traced directly to the changed requirement; similarity to the new text 1.00 (M3) |
| CODE-src/model.py | code | may_require_change | 0.74 | REQ-0001@v2 → CODE-src/model.py | traced directly to the changed requirement; similarity to the new text 0.74 (M3) |
| UC-02 | use_case | may_require_change | – | REQ-0001@v2 → UC-02 | realizes the changed requirement |
| CLS-User | class | may_require_change | – | REQ-0001@v2 → CLS-User | traced directly to the changed requirement |

## Diagnostics

What a component did not assess or could not do.

| File | Component | Status | Requirement | Message |
|---|---|---|---|---|
| artifact_evaluation.json | S4 | warning | – | shared model replayed from the real Qwen run demo1 (user's laptop); code, diagrams and checks regenerated with req2code's own functions |
| class_diagram.json | S4 | warning | – | shared model replayed from the real Qwen run demo1 (user's laptop); code, diagrams and checks regenerated with req2code's own functions |
| code_skeletons.json | S4 | warning | – | shared model replayed from the real Qwen run demo1 (user's laptop); code, diagrams and checks regenerated with req2code's own functions |
| issues.json | S1 | not_assessed | REQ-0001@v1 | contains pronoun(s) ['their'] but no saved RaAAR prediction for it |
| issues.json | S1 | not_assessed | REQ-0002@v1 | contains pronoun(s) ['it'] but no saved RaAAR prediction for it |
| use_cases.json | S4 | warning | – | shared model replayed from the real Qwen run demo1 (user's laptop); code, diagrams and checks regenerated with req2code's own functions |

## Trace graph

Dashed arrows = links marked suspect after the change.

```mermaid
flowchart LR
  n_REQ_0001_v1["REQ-0001@v1"] -->|has_issue| n_ISS_0001["ISS-0001"]
  n_ISS_0001["ISS-0001"] -->|resolved_by| n_RES_0001["RES-0001"]
  n_REQ_0001_v1["REQ-0001@v1"] -->|refined_to| n_REQ_0001_v2["REQ-0001@v2"]
  n_REQ_0002_v1["REQ-0002@v1"] -->|realized_by| n_UC_01["UC-01"]
  n_REQ_0001_v2["REQ-0001@v2"] -.->|realized_by| n_UC_02["UC-02"]
  n_REQ_0002_v1["REQ-0002@v1"] -->|traces_to| n_CLS_Manager["CLS-Manager"]
  n_UC_02["UC-02"] -.->|designed_by| n_CLS_User["CLS-User"]
  n_REQ_0001_v2["REQ-0001@v2"] -.->|traces_to| n_CLS_User["CLS-User"]
  n_CLS_Manager["CLS-Manager"] -->|implemented_by| n_CODE_src_model_py["CODE-src/model.py"]
  n_CLS_User["CLS-User"] -.->|implemented_by| n_CODE_src_model_py["CODE-src/model.py"]
  n_REQ_0001_v2["REQ-0001@v2"] -.->|traces_to| n_CODE_src_model_py["CODE-src/model.py"]
  n_REQ_0002_v1["REQ-0002@v1"] -->|traces_to| n_CODE_src_model_py["CODE-src/model.py"]
  n_CLS_Manager["CLS-Manager"] -->|implemented_by| n_CODE_src_java_Manager_java["CODE-src/java/Manager.java"]
  n_REQ_0002_v1["REQ-0002@v1"] -->|traces_to| n_CODE_src_java_Manager_java["CODE-src/java/Manager.java"]
  n_CLS_User["CLS-User"] -.->|implemented_by| n_CODE_src_java_User_java["CODE-src/java/User.java"]
  n_REQ_0001_v2["REQ-0001@v2"] -.->|traces_to| n_CODE_src_java_User_java["CODE-src/java/User.java"]
  n_REQ_0001_v2["REQ-0001@v2"] -->|refined_to| n_REQ_0001_v3["REQ-0001@v3"]
```

## Use Cases diagram (PlantUML)

```plantuml
@startuml
left to right direction
skinparam shadowing false
actor "Manager" as A1
actor "User" as A2
rectangle "input" {
  usecase "Send Monthly Report" as UC1
  usecase "Reset Password" as UC2
}
A1 --> UC1
A2 --> UC2
@enduml
```

## Classes diagram (PlantUML)

```plantuml
@startuml
skinparam shadowing false
hide empty members
class Manager {
}
class User {
  identity : String
  password : String
  +resetPassword()
}
@enduml
```
