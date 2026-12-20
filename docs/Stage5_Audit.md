# Stage 5 entry audit — 2026-12-18

Windows, Python 3.12.3, repository `venv`, `HF_HUB_OFFLINE=1`, no LLM provider. `pip check`: no broken requirements. The data CSV, processed chunks, 53-vector FAISS index, metadata and cached bge-m3 weights are present.

- `python -m pytest tests -q`: **1 failed, 99 passed, 10 subtests passed in 44.00s**. Only T1 failed the unmodified standalone top-three retrieval assertion. The policy agent also uses intent mapping.
- `python run_support.py`: missing required argument `complaint`. Supplying `"Can I exchange the wrong size?" --order SYN-ORD-023946` completed all five stages: `success`, `PolicyRetriever`, sufficient evidence, human approval required.
- The checkout has a prior branded Streamlit prototype and a preliminary review. It lacks persistent decisions, rejection reasons, an agent trace, a strict timed final evaluation and reproducible screenshot demos. The analyzer reports sentiment and escalation signals, not a separate urgency score. An optional provider can also refine otherwise unclassified intent.
- Installed Transformers 5.27.1 requires Hub `>=2.4.0,<3.0` and uses 2.7.0. A Hub-only downgrade would break this environment. Verify a compatible Transformers version separately.
- Policy PDFs, metadata, chunks and a historical evaluation were already tracked despite ignore patterns. Exclude from the next tree, retain locally, and review history before publication. A pre-existing merge is uncommitted. No missing input blocks local evaluation.

Plan: (1) neutral review desk and durable decisions, (2) nine real pipeline checks with timing and claim-specific evidence comparisons, (3) browser demos, (4) measured evaluation report, (5) clean-install and startup checks.

## Delivery change list

| Area | Files and scope |
|---|---|
| Application | Restored the original Support Desk design in `app/ui/{desk.html,desk.js,desk.css,storefront.svg}` and connected it to `app/streamlit_app.py`, `app/__init__.py` and `.streamlit/config.toml`. Moved the prototype's `src/review.py` to `app/review.py` and added decision persistence. Updated `tests/test_review.py` to use isolated temporary logs. |
| Pipeline and agents | `src/pipeline.py`: reconciled the existing merge using the guarded five-step implementation. `src/agents/resolution.py`: require follow-up for the sale-policy gap and cite both refund sections. `src/agents/messages.py`: qualify voucher refunds in both languages. `tests/test_agents.py` and `tests/test_integration.py`: regression checks. The existing `src/state.py`, `src/integration_guardrails.py` and `tests/test_system_integration.py` were already in the merge. |
| Evaluation | Added `tests/__init__.py`, `tests/run_final_evaluation.py`, `tests/test_final_cases.py`. `tests/run_pipeline_questions.py`: preserve the earlier output, record routing and use only the final response. `tests/run_questions.py`: UTF-8 console output. No edits to `tests/test_retrieval.py` or the case inputs. |
| Presentation | `docs/demos/DEMO_SCRIPT.md`, `exchange.png`, `approved.png`, `escalation.png`, `rejected.png` and `arabic.png` under `docs/demos/`. Replaced the preliminary untracked `docs/evaluation.md` with `docs/Evaluation_Results.md`. Added this audit and updated `README.md`. |
| Reproducibility | `requirements.txt`, `scripts/desk.py`, `.gitignore`, `run_support.py` (default complaint and UTF-8). Removed unused imports from `src/agents/keyword_retriever.py`, `src/data_preparation/validate_customers.py` and `tests/test_agents.py`. Removed a stale script-path insertion and made the dataset report write UTF-8. |
| Local artifacts | Staged **index-only** removal of `data/policies/*.pdf`, `data/index/policy_meta.json`, `data/processed/policy_chunks.jsonl` and `data/eval/pipeline_results.json`. Local copies remain. No commit or history rewrite. |

## Verification notes

The first fresh install supported the app, CLI, FAISS and tests. A separate clean-copy exercise found that pandas needed the optional `tabulate` dependency for the customer validation report. The pinned requirements now include it. With the index absent, `tests/test_final_cases.py` returned `9 skipped`; the UI gave a recovery message without an approval control. Chromium also confirmed that the unknown order `SYN-ORD-999999` plus the size-exchange complaint produces a blocked, fallback-only view. In the narrow layout, clicking a numbered citation navigated to its matching source, whose expander displayed the passage.

In an isolated copy of the working files excluding ignored artifacts, `scripts/desk.py setup` installed a new `.venv` and `pip check` reported no broken requirements. Restoring only the source PDFs, the dataset validation script completed and the processor reported 56 lines with all checks passing. The combined verification command hit its 480-second timeout during indexing. Rerunning `python scripts/desk.py build --offline` separately in that copy with `OMP_NUM_THREADS=4` indexed 53 chunks. The rebuilt index passed the final cases: `9 passed, 3 warnings in 21.40s`. The model was already cached on the machine. This checked a clean file export, not a remote Git clone.
