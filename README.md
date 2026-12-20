# Smart Customer Support & Complaint Manager

**VELORA Support Desk** turns an English or Egyptian Arabic complaint into a cited **draft** for a human reviewer. VELORA is a fictional retailer for this academic demo. All order and customer records are **synthetic**. The reference policies come from the ZARA Egypt Help Center; citations retain their original titles and links. The application cannot send messages, issue refunds, cancel orders or open service tickets.

[Evaluation results](docs/Evaluation_Results.md) · [Presentation script and screenshots](docs/demos/DEMO_SCRIPT.md) · [Stage 5 audit](docs/Stage5_Audit.md)

## Quick start

Use **64-bit Python 3.12** (tested with 3.12.3 on Windows). Start in the repository root. There is no required API key. The first installation needs internet access for packages. The first valid request also needs the `BAAI/bge-m3` weights unless already cached.

**Required local files:** `data/customers/customers.csv` is versioned. Supply a matching `data/index/policy.faiss` and `data/index/policy_meta.json`, or [build them](#build-the-index). For the entire test suite also supply `data/processed/policy_chunks.jsonl` from the same build. A checkout without these artifacts can open the UI but cannot generate policy-backed drafts.

Windows PowerShell:

```powershell
py -3.12 scripts/desk.py run
```

Linux/macOS with Python 3.12:

```bash
python3.12 scripts/desk.py run
```

The launcher creates `.venv` and installs `requirements.txt` if the environment is absent. For an existing environment use `python scripts/desk.py setup` after dependency changes or an interrupted install. Substitute `py -3.12` or `python3.12` for `python` as needed. On a machine with cached weights use `python scripts/desk.py run --offline`. This flag controls model access, not package installation.

Open **http://127.0.0.1:8501**. Choose **Load example → Good demo · Size exchange → Generate draft**. Check **Case notes**, **Agent trace** and **Policy sources**, then record a decision. The first request loads the model. Later requests in the process reuse the same agents.

After editing code, stop the server with **Ctrl+C** and run the same command again. File watching is disabled in `.streamlit/config.toml` because scanning Transformers triggers optional image imports. The text model does not require `torchvision`.

### Manual setup and direct commands

Only create `.venv` if it does not already exist. On Windows, `python` may point to Miniconda. Recreating an existing environment with a different Python version can break NumPy and FAISS even if `pip check` passes. In VS Code, use **Python: Select Interpreter** and choose `.venv\Scripts\python.exe`.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
python -m streamlit run app/streamlit_app.py
```

On Linux/macOS use `python3.12 -m venv .venv` and `source .venv/bin/activate` for the first two commands. With cached weights set `$env:HF_HUB_OFFLINE="1"` in PowerShell or `export HF_HUB_OFFLINE=1` in a POSIX shell. For an initial download unset it with `Remove-Item Env:HF_HUB_OFFLINE -ErrorAction SilentlyContinue` or `unset HF_HUB_OFFLINE`.

### Build the index

With the environment active and the authorized source PDFs in `data/policies/`:

```powershell
python src/processing/process_policies.py
python -m src.retrieval.build_index
```

If the processed JSONL is available, skip the first command. The equivalent launcher command for indexing is `python scripts/desk.py build`. Rebuild metadata and vectors together. Restart the app after replacing them. If weights fail to load, check offline mode and reinstall the complete requirements in a fresh environment. The tested Transformers 5.5.4 uses `huggingface-hub>=1.5.0,<2.0`; downgrading Hub alone in an environment that requires Hub 2.x creates a conflict.

## Tests and evaluation

Run in the activated environment:

```powershell
python run_support.py
python run_support.py "Can I exchange the wrong size?" --order SYN-ORD-023946
python -m tests.run_questions
python -m tests.run_final_evaluation
python -m pytest tests/test_final_cases.py -q
python -m pytest tests -q
```

Without activation use `python scripts/desk.py demo`, `python scripts/desk.py evaluate` and `python scripts/desk.py test`. The final runner processes T1–T7 plus AR1 and AR2, returns nonzero on a failed grade and writes `data/eval/final_results.json`. `python -m tests.run_pipeline_questions` is the earlier exploratory runner, with extra examples and output in `data/eval/pipeline_review.json`.

**Measured results:** the corrected system passed **7/7** English development cases and **2/2** Arabic checks. The full suite reported **111 passed, 1 failed**, plus 10 passing subtests and 3 warnings. The failure is intentional to retain visibility of the standalone retrieval miss: T1 warranty ranks sixth, outside the top three. Retrieval alone achieved **6/7** on answerable questions, which include the two Arabic inputs and exclude T5 and T7. The policy agent recovers the warranty passage via the intent map. [Read the initial failures, corrections, timing and evidence review](docs/Evaluation_Results.md).

## Status and architecture

| Stage | Scope | Status |
|---|---|---|
| 1. Data preparation | PDF extraction, chunking and synthetic order generation | Complete |
| 2. Retrieval | bge-m3, FAISS and section/page citations | Complete; known T1 miss |
| 3. Agents | Analysis, context, research, resolution, validation | Complete |
| 4. System integration | Shared state, guarded pipeline and routing | Complete |
| 5. Application and evaluation | Streamlit, decisions, final cases and demos | Complete; development evaluation only |

```text
Help Center PDFs → PyMuPDF → cleaned, section-aware JSONL → bge-m3 → FAISS + metadata
                                                                         │
Synthetic customers.csv ───────────────────────────────────┐             │
                                                           ▼             ▼
Complaint + optional IDs → input checks → analyzer → customer context → policy research
                                                                         │
Human reviewer ← routed final response ← response validator ← resolution ─┘
      │
      └─ approve / edit then approve / reject with reason → local decision log
```

The synthetic dataset contains 25,000 orders across 19,101 customers. Its test-only scenario column is dropped at load time. Dates use the dataset snapshot, **2026-12-12**, not the computer clock. See the [data validation report](data/customers/customers_validation_report.md). Regenerate only if needed: `python src/data_preparation/generate_customers.py` then `python src/data_preparation/validate_customers.py` rewrites the local dataset and report.

The policy processor uses no LLM. It removes website chrome and retains source metadata and FAQ pairs. The build used 14 PDFs, 56 chunks and 53 vectors after merging four short contact sections. FAISS uses normalized vectors and inner product. The standalone retriever returns six passages by default. Policy research combines required intent sections, context and semantic hits.

## System integration

```python
from src.pipeline import process_complaint

state = process_complaint("Can I exchange the wrong size?", order_id="SYN-ORD-023946")
print(state["status"], state["error"] or state["final_response"])
```

Agents contribute `analysis`, `context`, `evidence`, `resolution` and `validation`. The pipeline validates each update, records completed agents, and owns `status`, `action`, `final_response`, `needs_human`, `requires_human_approval`, `routing_reason`, `valid` and `error`. Read the **top-level routed response**, never the proposed or flagged text. `needs_human` indicates extra follow-up; approval is mandatory even when it is false.

| Status | Review behavior |
|---|---|
| `invalid_input` | Show the input error; no agent or model runs. |
| `success` | Review a validated draft and its citations. |
| `handoff` | Review a checked reply and arrange the required human follow-up separately. |
| `blocked` | Show only a safe fallback, block approval and require a person. |
| `error` | Show recovery instructions and safe fallback, without a proposed reply. |

The **Response draft** shows the customer letter. Review the supporting passages separately in **Policy sources**. Editing rechecks the reply and its internal citations; keep each policy statement on its own line. Approval enables copying or downloading the letter without reference numbers. Rejection requires a reason. **History** reads `data/eval/decisions.jsonl` across sessions. The log stores timestamps, input IDs, complaint, original and reviewed text with citations, decision and reason. This is a local, single-installation tool, without user accounts or access isolation.

The default pipeline requires the real retriever. The CLI's explicit `--keyword` test mode is not the application path. The agents are deterministic by default. An optional provider can refine uncertain intent and rephrase drafts within a four-call budget. This path was not tested. If enabled separately, keep credentials only in a local ignored `.env` and load them into the process; the app does not automatically read that file. See [agent details](src/agents/README.md).

## Repository guide

```text
.streamlit/config.toml        Local light theme and loopback binding
app/                          Streamlit entry point, review logic, CSS and illustration
scripts/desk.py               Cross-platform launcher
src/data_preparation/         Synthetic data generator and validator
src/processing/               PDF extraction and chunking
src/retrieval/                Index builder and policy search
src/agents/                   Five agents, templates and guardrails
src/state.py                  Shared state contracts
src/integration_guardrails.py Runtime checks and safe routing
src/pipeline.py               process_complaint entry point
run_support.py                Terminal demo
try_agents.py                 Developer inspection of individual agents
tests/                        Questions, evaluation runners and regression tests
data/customers/               Synthetic CSV and validation report
docs/                         Evaluation, demos, audit and data preparation report
```

## Limits and data handling

`data/policies/`, `data/processed/`, `data/index/`, `data/eval/`, environments and secrets are ignored. Keep all policy and raw evaluation artifacts local. Older private Git history may contain artifacts; ignore rules do not remove historical copies. Do not redistribute that history without review.

The small development set also informed model selection. Retrieval has no reliable not-found score cutoff. Extracted payment-method names are missing, rule-based language recognition is limited, and templates can be verbose. No live order, refund or delivery system is connected. See [limitations and future work](docs/Evaluation_Results.md#limitations-and-next-steps).
