# Smart Customer Support — Multi-Agent

Multi-agent customer support system using Retrieval-Augmented Generation (RAG) to analyze complaints and generate evidence-based response drafts.

This repository currently contains **Phase 1 (Data Preparation)**: the collected/synthetic data foundation and the deterministic policy-processing pipeline. Agents, the vector index, and the user interface are **not** implemented yet.

---

## Overview

The goal is a support assistant that, given a customer complaint, retrieves the relevant official policy evidence and produces a **traceable, evidence-based response draft** rather than a free-form guess. Responses must cite the policy section and page they rely on.

The project uses **ZARA Egypt** as a case study. Policy knowledge is drawn from the official ZARA Egypt Help Center, and order/customer records are **synthetic**.

---

## Project Status

| Phase | Scope | Status |
|---|---|---|
| 1. Data Preparation | Policy sourcing, synthetic order dataset, PDF extraction & chunking | **Completed** |
| 2. Retrieval Preparation | Embeddings + FAISS vector index | Pending |
| 3. RAG / Agents | Retrieval pipeline and multi-agent orchestration | Pending |
| 4. Interface | Streamlit application | Pending |
| 5. Evaluation | Retrieval and response-quality evaluation | Pending |

> Per the project report: the immediate next step is to review a sample of the extracted chunks, then build embeddings and a FAISS vector index. Agent development and the Streamlit interface have not started.

---

## Architecture

### Implemented (Phase 1)

```
Official policy PDFs ──► PyMuPDF extraction ──► noise cleaning ──► section/FAQ chunking ──► traceable JSONL chunks
Synthetic reference  ──► order generation     ──► validation
```

- **Policy pipeline** (`src/processing/process_policies.py`): deterministic, no LLM. Extracts text page by page, removes website chrome (navigation, headers/footers, timestamps, tracking URLs), chunks by meaningful sections, keeps each FAQ question with its answer, and records source file, URL, and page for every chunk.
- **Dataset pipeline** (`src/data_preparation/`): generates and validates a synthetic ZARA Egypt order/customer dataset.

### Planned (not implemented)

```
Customer complaint
      │
      ▼
Complaint Analyzer ──► Evidence Retriever (embeddings + FAISS) ──► Response Drafter
      │                          │                                    │
      └──────────────► Orchestrator ◄──────────────────────────────────┘
                                 │
                                 ▼
                    Policy/Guardrail Validator
                                 │
                                 ▼
                 Evidence-based response draft (with citations)
```

Planned components:

1. **Embedding & indexing** — embed policy chunks and store them in a FAISS index.
2. **Retrieval layer** — top-k evidence retrieval with source traceability (file, section, page).
3. **Multi-agent layer** — complaint analysis, evidence retrieval, response drafting, and policy-compliance validation.
4. **Interface** — a Streamlit app for submitting complaints and reviewing drafts with citations.

---

## Repository Structure

```
.
├── README.md
├── requirements.txt
├── .gitignore
├── src/
│   ├── data_preparation/
│   │   ├── generate_customers.py        # synthetic order/customer generation
│   │   └── validate_customers.py        # dataset integrity validation
│   └── processing/
│       └── process_policies.py          # PDF extraction, cleaning, chunking
├── data/
│   └── customers/
│       ├── customers.csv                # 25,000 synthetic orders
│       └── customers_validation_report.md
└── docs/
    └── Smart_Customer_Support_Data_Preparation_Report.docx
```

**intentionally not tracked** (see `.gitignore`):

- `data/policies/` — original ZARA PDFs (redistribution rights not confirmed).
- `data/processed/` — extracted policy content (`policy_chunks.jsonl`), same rights concern.

To reproduce the policy outputs locally, place the source PDFs in `data/policies/` and run the processor; the generated files stay untracked.

---

## Completed Work (Phase 1)

### Policy document processing

- **14 PDFs processed**: 13 official ZARA Egypt Help Center policy documents + 1 FAQ reference.
- **37 pages** processed, all with extractable text.
- **56 chunks** produced: 30 policy-section chunks + 26 FAQ Q&A chunks.
- **28 FAQ questions** parsed; **2** marked "Not Available" were excluded from indexing (unanswered questions are never treated as evidence).
- **Integrity**: 0 empty chunks, 0 missing required metadata, 0 duplicate chunk IDs, 0 JSON parsing errors.
- **Critical values preserved**: deadlines, fees (EGP), delivery ranges, and refund values were explicitly verified.
- **Traceability**: every chunk carries `source_file`, `source_url`, `page`/`page_end`, `category`, `section`, and `text`; FAQ chunks also carry `question`.

> These processing results are reported here for context. The generated `policy_chunks.jsonl` and the source PDFs are **not** included in this repository.

### Synthetic customer & order dataset

- **25,000 synthetic order records** across **19,101 synthetic customers**.
- **20-column schema** covering order, delivery, payment, product, pricing, and test-scenario fields.
- **65 edge-case records** across **15 scenario tags** for downstream testing.
- **33 of 33** integrity checks passed (see `data/customers/customers_validation_report.md`).

The `scenario_tag` column is intended **for testing only** and should not be exposed to agents during normal operation.

---

## Technologies

**Implemented**

- Python 3.11
- [PyMuPDF](https://pymupdf.readthedocs.io/) — PDF text extraction
- pandas / NumPy — synthetic data generation and validation

**Planned**

- Embedding model (to be selected) and FAISS for vector search
- Multi-agent orchestration for analysis, retrieval, drafting, and validation
- Streamlit for the user interface

---

## Getting Started

### Prerequisites

- Python 3.11+

### Setup

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### Regenerate the synthetic dataset

```powershell
python src/data_preparation/generate_customers.py
python src/data_preparation/validate_customers.py
```

### Run the policy processing pipeline

Place the source PDFs in `data/policies/`, then run:

```powershell
python src/processing/process_policies.py
```

Outputs are written to `data/processed/` and remain untracked. The script performs no LLM rewriting and no embedding generation.

---

## Data & Privacy Notes

- All order and customer records are **synthetic** and must not be described as real ZARA transactions or customers.
- Olist aggregate statistics were used only as a statistical reference; no raw Olist records or identifiers were copied.
- Several business distributions and payment mappings are documented synthetic assumptions (see the validation report).
- Original policy PDFs and extracted policy text are **excluded** from this repository pending confirmation of redistribution rights.

---

## Roadmap / Pending Stages

- [ ] Review a sample of the extracted chunks.
- [ ] Build embeddings and a FAISS vector index.
- [ ] Implement the retrieval pipeline with citations.
- [ ] Implement the multi-agent workflow (complaint analysis, evidence retrieval, response drafting, validation).
- [ ] Build the Streamlit interface.
- [ ] Add evaluation for retrieval quality and response groundedness.

---

## Limitations

- Only the data-preparation and policy-processing stage is complete; no retrieval or agent behavior exists yet.
- The synthetic dataset simplifies split shipments and is intended for development and testing only.
- Policy artifacts are withheld from the repository, so the published repository is not self-contained for re-running the policy stage without the original PDFs.
