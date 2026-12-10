# M3 Traceability, coverage and change impact

| Item | Detail |
|---|---|
| Method | DoCIT Phase 1: TF-IDF over identifier-split tokens (uni+bigrams, sublinear tf), per-requirement min–max scores; tested with a draft glossary and static Java call/import/inheritance edges |
| Benchmarks | FTLR (Hey et al., ICSME 2021): iTrust, eTour, SMOS |
| Integration | the M3 `external/s3_docit/docit_traceability_adapter.py` (unchanged) in live mode: top 5 code files, raw cosine ≥ 0.05, status `candidate`, human review required. `integration/adapters/s3_adapter.py` converts to `traces_to` links and adds coverage (guide E.3) and change impact (suspect paths + the M3 ranking + its `needs_review` list) |
| Verification | DoCIT source files and draft knowledge file byte-identical to the M3 manifest (SHA-256); its experiment re-run on the FTLR archive reproduces all 15 comparisons, including static-graph counts |

| Project | Method | MAP | P@5 | R@5 | F1@5 | nDCG@10 |
|---|---|---|---|---|---|---|
| iTrust | no context | 0.293 | 0.194 | 0.392 | 0.246 | 0.368 |
| iTrust | + static graph | 0.307 | 0.198 | 0.398 | 0.250 | 0.377 |
| eTour | no context | 0.405 | 0.347 | 0.344 | 0.323 | 0.476 |
| eTour | + static graph | 0.425 | 0.354 | 0.349 | 0.328 | 0.485 |
| SMOS | no context | 0.375 | 0.504 | 0.167 | 0.245 | 0.450 |
| SMOS | + static graph | 0.396 | 0.531 | 0.174 | 0.257 | 0.472 |

Static graphs: iTrust 226 files / 1,331 edges; eTour 115 / 443; SMOS 98 / 846. The unreviewed glossary gives the same result as no context.
