# Run the whole pipeline: requirements → traceability

One command runs all four students' components in order and writes every result to `runs/<run_id>/`:

| Step | Component | What happens | Needs |
|---|---|---|---|
| 1 | shared ingest | requirements get stable IDs (`R1` → `REQ-0001@v1`) | – |
| 2 | M1 | issues with verbatim evidence, explanation, clarification question | – |
| 3–5 | M2 (EVIDENT-RC) | classification, issue category, resolution, refined version `@v2` | cache (demo) or M2's environment |
| 6 | M4 (req2code) | use cases, class diagram (PlantUML), Python + Java code, each with `derived_from` | **LLM**: Ollama + `qwen2.5:7b-instruct` |
| 7 | M3 (the M3 DoCIT adapter) + shared links | trace links, candidate requirement → code links, coverage, unsupported artifacts | CPU |
| 8 | change handler + M3 | new version `@v3`, suspect links, change impact | CPU |
| 9 | report | `REPORT.md`, `report.html`, `results/<run_id>.zip` | – |

```
python -m integration.run_pipeline --run-id <name> [--input my_requirements.txt]
       [--change REQ-0001 "new text"] [--s2-live] [--no-reference] [--no-zip]
```

Input file: one requirement per line, `R1: The system shall ...` (lines starting with `#` are ignored).
`--no-reference` leaves out the manual R1 reference issue (use it for any input other than the demo).

---

## A. On your laptop (macOS / Linux; Windows: see A.4)

**A.1 Setup (once, about 5 minutes, no GPU)**
```bash
cd TeamIntegration
bash setup.sh            # venv, packages, spaCy model, WordNet; ends with the test result line
```
Expected last line: `57 passed, 1 skipped` (the skip needs M2's source code, which is not in this package).

**A.2 Start the LLM for M4 (once per session)**
Install Ollama from https://ollama.com/download, then:
```bash
ollama pull qwen2.5:7b-instruct      # 4.7 GB, once
ollama serve &                        # skip if the Ollama app is already running
curl -s http://127.0.0.1:11434/api/tags | grep qwen2.5   # must print the model
```

**A.3 Run and save the results**
```bash
bash run_demo.sh demo-laptop          # demo requirements + the MFA change
# or your own requirements:
.venv/bin/python -m integration.run_pipeline --run-id shop1 --input my_reqs.txt --no-reference
```
Time: about 10–15 LLM calls for the demo; 1–2 minutes on a GPU, 10–30 minutes on a laptop CPU.
Results: `runs/demo-laptop/` (all JSON files, `REPORT.md`, `report.html`, diagrams, code) and `results/demo-laptop.zip`.
Open `runs/demo-laptop/report.html` in a browser.

**A.4 Windows (PowerShell)**
```powershell
cd TeamIntegration
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-integration.txt -r requirements-s3s4.txt
.\.venv\Scripts\python -m spacy download en_core_web_sm
.\.venv\Scripts\python -m nltk.downloader wordnet omw-1.4
$env:PYTHONUTF8=1
.\.venv\Scripts\python -m pytest -q
ollama pull qwen2.5:7b-instruct
.\.venv\Scripts\python -m integration.run_pipeline --run-id demo-win --change REQ-0001 "The system shall allow users to reset their password using MFA."
```

---

## B. On Jetstream2

```bash
# on your PC
scp TeamIntegration_complete.zip shparaju@149.165.159.61:~/
ssh shparaju@149.165.159.61

# on Jetstream2
unzip -q TeamIntegration_complete.zip && cd TeamIntegration
bash setup.sh

# your own Ollama on the GPU (models in your home folder; the disk is shared, check space first: df -h ~)
export OLLAMA_MODELS=$HOME/ollama_models OLLAMA_HOST=127.0.0.1:11435 OLLAMA_KEEP_ALIVE=-1
setsid nohup ollama serve > ollama.log 2>&1 &
sleep 5 && ollama pull qwen2.5:7b-instruct
curl -s http://127.0.0.1:11435/api/generate -d '{"model":"qwen2.5:7b-instruct","prompt":"hi","stream":false}' | head -c 80; echo
ollama ps                                   # must say 100% GPU (if it says CPU, see the note below)
export OLLAMA_HOST=http://127.0.0.1:11435

# run (long inputs: keep it running after you log out)
setsid nohup bash run_demo.sh demo-js2 > pipeline.log 2>&1 &
tail -f pipeline.log                         # ends with "report: ..." and "zip: ..."

# stop Ollama, then copy the results to your PC
pkill -u $USER -f "ollama serve"
```
```powershell
# on your PC
scp shparaju@149.165.159.61:~/TeamIntegration/results/demo-js2.zip "$env:USERPROFILE\Downloads\"
```
GPU note: if `nvidia-smi` says "Insufficient Permissions", your account is not in the `vglusers` group; ask the
instance admin to add you, or run the same commands in Google Colab with a T4 GPU (section C).

---

## C. Google Colab (free T4 GPU), if Jetstream2 has no GPU for you

```python
# 1  Runtime -> Change runtime type -> T4 GPU, then upload TeamIntegration_complete.zip
!unzip -q TeamIntegration_complete.zip && cd TeamIntegration && NO_VENV=1 bash setup.sh
!apt-get -qq install -y zstd > /dev/null; curl -fsSL https://ollama.com/install.sh | sh
import subprocess, time, os
subprocess.Popen(["ollama", "serve"], stdout=open("/content/ollama.log", "w"), stderr=subprocess.STDOUT); time.sleep(6)
!ollama pull qwen2.5:7b-instruct
# 2  run
%cd /content/TeamIntegration
!bash run_demo.sh demo-colab
# 3  download
from google.colab import files; files.download("results/demo-colab.zip")
```

---

## D. What you get in `runs/<run_id>/`

| File | Content |
|---|---|
| `REPORT.md`, `report.html` | everything below in one readable report: full trace chains, trace matrix, coverage, impact, diagnostics |
| `requirements.json`, `refined_requirements.json` | every requirement version (v1, v2 refined, v3 changed) |
| `issues.json`, `clarification_questions.json` | M1 |
| `classifications.json`, `resolutions.json` | M2 |
| `use_cases.json`, `class_diagram.json`, `code_skeletons.json`, `artifact_evaluation.json` | M4 |
| `artifacts/diagrams/*.puml`, `artifacts/code/` | diagrams (PlantUML) and code (Python + Java) |
| `trace_links.json` | every link: explicit (from `derived_from`), DoCIT candidates (M3), suspect after a change |
| `coverage_report.json` | uncovered requirements, unsupported artifacts, coverage ratios, checks (M3) |
| `requirement_changes.json`, `change_impact.json` | the change and its impact (change handler + M3) |

Re-running: IDs are never reused, so every run needs a new `--run-id`. M2 and M4 results are cached in
`cache/s2_*` and `cache/s4_*`: the same requirements run again without a GPU. Commit `cache/s4_*` of the demo so the
team's tests use the real Qwen output instead of the mock.

## E. Settings

| Variable | Default | Meaning |
|---|---|---|
| `OLLAMA_HOST` | `http://127.0.0.1:11434` | where M4's LLM runs |
| `S4_MODEL` | `qwen` | model key in `external/s4_req2code/configs/models.json` (`mock` = offline mock, tests only) |
| `S4_CONDITION` | `B` | req2code condition: `B` full method (rules + ambiguity resolution + 4 agents), `A` no hint |
| `S4_PYTHON` | this venv | a different Python for req2code, if you keep its own environment |
| `S4_LIVE` | `1` | `0` = only replay cached S4 runs |
| `EVIDENT_RC_DIR`, `EVIDENT_RC_PYTHON` | `../EvidentRC/c2` | M2's code and Python, for `--s2-live` |

## F. Checks

```bash
.venv/bin/python -m pytest -q                      # 57 passed, 1 skipped
.venv/bin/python -m integration.report runs/<id>   # rebuild the report of a finished run
```
If a step fails, the message names the log file: M4 writes `cache/s4_<key>/runner.log`, M2
`cache/s2_<key>/runner.log`.
