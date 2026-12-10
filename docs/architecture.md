# Architecture

![Architecture](figures/arch.png)

## Principles

| Principle | How |
|---|---|
| Module code stays unchanged | each module sits in `external/`; an adapter in `integration/adapters/` converts its input/output |
| Conflicting environments | M2 (`s2_runner.py`) and M4 (`s4_runner.py`) run as subprocesses with their own Python; M1 runs in saved-output mode; M3 runs in-process on CPU |
| Everything traceable | stable typed IDs, versions never edited, typed links with method/status/creator |
| Runs without GPU | LLM results cached under a hash of input + settings (`cache/s2_*`, `cache/s4_*`) |
| Nothing silently skipped | every file carries `diagnostics` (`not_assessed`, `not_implemented`, `warning`, `error`) |

## Shared contract (`shared/schemas/`, 15 schemas)

| Object | Producer | Key fields |
|---|---|---|
| requirement | ingest, M2 | `REQ-0001@v1`, text, status (active/superseded) |
| issue (+ evidence) | M1 | type, category, verbatim quote, char offsets |
| clarification question | M1 | question, target role, status |
| classification | M2 | category, quality attribute, quote, confidence |
| resolution, refined requirement | M2 | type, applied resolutions, new version |
| use case, class diagram | M4 | `derived_from` (requirement versions, use cases) |
| code skeleton | M4 | path, implements, compiles, hash |
| trace link | builder, M3 | link type, method, status, score, created_by |
| coverage report | M3 adapter | uncovered, unsupported, coverage ratios, checks |
| requirement change | change handler | from/to version, suspect links |
| change impact | M3 adapter | impacted artefact, path, score, reason |

## Link types

`has_issue`, `has_evidence`, `asks`, `resolved_by`, `refined_to`, `classified_as` (requirement side);
`realized_by` (req→use case), `designed_by` (use case→class), `implemented_by` (class→code), `traces_to` (req→any artefact).
Methods: `explicit`, `embedding`, `rule`, `manual`. Status: `valid`, `candidate` (M3, never auto-validated), `suspect` (after a change).

## Change handling

A change creates `REQ-xxxx@v(n+1)`, adds `refined_to` from the old version, marks all links downstream of the old version `suspect`, and M3 lists the artefacts on those paths, scored against the new text. Artefacts are not regenerated: the list is for human review.

![Trace chain](figures/chain.png)
