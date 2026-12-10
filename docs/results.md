# Results

![Module results](figures/results.png)

## Integrated run `runs/final1`

Input: R1 "The system shall allow users to reset their password." R2 "The system shall send the monthly report to the manager after it is approved." Change: R1 → "... using MFA."

| Step | Result |
|---|---|
| M1 | ISS-0001 missing information (security) on R1, evidence "reset their password", question CQ-0001; pronouns "their"/"it" not assessed (no RaAAR prediction) |
| M2 | both functional ("allow users to reset their password." 1.0; "send the monthly report" 0.8); RES-0001 → REQ-0001@v2 |
| M4 (Qwen2.5-7B, 5 calls, 216 s CPU) | UC-01 Send Monthly Report (Manager), UC-02 Reset Password (User); classes Manager, User(identity, password, resetPassword()); model.py, User.java, Manager.java compile; 1 inconsistency (UC-01 has no method) |
| M3 | 4 candidates: R1 → User.java 1.00, model.py 0.75; R2 → Manager.java 1.00, model.py 0.32; top file on M4 chain 2/2 |
| Coverage | 2/2 requirements; 0 unsupported; use case→class 50%; class→code 100% |
| Change | REQ-0001@v3; 9 links suspect; impacted: User.java, model.py, UC-02, CLS-User |
| Tests | 57 passed, 1 skipped (the skip needs EVIDENT-RC source) |

`final1` replays M4's shared model from the real Qwen run on the team laptop (`cache/s4_cdfaf1acc634`, marked `replayed_from: demo1`); req2code's own functions regenerate code, diagrams and checks. With Ollama running and that cache folder removed, the same command regenerates it live.

## Limits

No reference annotation exists for the integrated output, so these are behaviour checks, not accuracy. Module benchmarks use different data sets and are not comparable with each other.
