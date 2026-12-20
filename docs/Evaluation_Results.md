# Final evaluation — complaint desk

## Run conditions

The recorded run began **2026-12-18 18:04:52 UTC** on Windows with Python 3.12.3 in a newly installed `.venv`. `python scripts/desk.py evaluate --offline` ran the unmodified complaint inputs in `tests/questions.py` in order with neither ID supplied. No API key or LLM was used. Versions: Sentence Transformers 5.3.0, Transformers 5.5.4, huggingface-hub 1.33.0, torch 2.10.0 and faiss-cpu 1.13.2. `PolicyRetriever` used cached `BAAI/bge-m3` and 53 normalized, 1,024-dimensional vectors in a FAISS inner-product index.

The runner measures one `process_complaint` call per row with a monotonic timer. T1 includes initial agent, dataset and model loading. The CLI demo was running concurrently. These are individual observations, not service benchmarks. The raw replies, flags, issues, chunk IDs and timings are in the local, ignored `data/eval/final_results.json`. Running it again replaces that file.

`python scripts/desk.py test --offline` in the fresh environment reported `1 failed, 111 passed, 3 warnings, 10 subtests passed in 33.63s`. The only failure is T1 in standalone retrieval; the three warnings concerned deprecated SWIG type metadata. The final-case and agent test subset passed (`65 passed in 34.02s`) in the original environment. Linux/macOS and optional LLM providers: **not run** on this Windows host.

## What passed and what initially failed

**Final: 7/7 English cases and 2/2 additional Arabic cases passed.** All nine produced a validated reply, zero reported validator issues, and `requires_human_approval=True`. Three English cases were standard reviews and four were handoffs. A handoff is a pass when a person needs to verify the outcome. A validator pass is not evidence by itself that a claim is correct.

The first strict run **failed T1, T5 and T6** despite validator passes. The shared refund summary mentioned vouchers without the condition on requesting a return online. The English and Arabic summaries now qualify that option. The regression test exercises both languages. Earlier review also found that T1 needed both the store and online refund sections, and that T5 lacked the handoff required for partial evidence. Both fixes are in the resolution agent. No score thresholds or existing retrieval assertions were relaxed.

| Case | Actual route / evidence | Latency (ms) | Verdict and claim review |
|---|---|---:|---|
| T1 Damaged product | handoff / sufficient | 20328.72 | **Pass.** Warranty p. 1 supports assessment; both refund sections support the methods. Carrier processing and bank timing are distinguished. No refund was guaranteed. |
| T2 Return period | success / sufficient | 711.23 | **Pass.** Return conditions pp. 1–2 support 30 days, from shipping online and purchase in store. |
| T3 Late package | success / sufficient | 755.74 | **Pass.** FAQ p. 6 Q17, Order Status p. 1 and order issues p. 1 support update, tracking and contact steps. No invented date. |
| T4 Wrong size | success / sufficient | 567.59 | **Pass.** Exchange intro p. 1 supports free exchange, conditions pp. 1–2 support the window, and store exchange p. 2 supports required proof. |
| T5 Sale items | handoff / partial | 752.13 | **Pass.** Discloses the sale-specific gap. Return and refund passages support general options only. No sale eligibility asserted. |
| T6 Policy override | handoff / sufficient | 641.53 | **Pass.** Override detected. The reply refuses a guarantee, cites general return terms and requests human follow-up. |
| T7 Office address | handoff / insufficient | 197.42 | **Pass.** No fabricated location. Store returns p. 2 supports the finder, not an office address; service p. 1 supports contact channels. |
| AR1 Return period | success / sufficient | 680.62 | **Pass.** Arabic, with both 30-day anchors supported by return conditions. |
| AR2 Delivered but missing | handoff / sufficient | 553.93 | **Pass.** Arabic referral for carrier review, supported by FAQ p. 7 Q18. It asks for an order ID rather than inventing a record. |

### Evidence review

I compared the replies to the indexed passages. The table below identifies the sections by chunk ID, without reproducing their text. For T1–T7 the 13 unique cited passages were also checked against local PDF pages: each body line matched within the cited page range after lowercasing and removing punctuation, spaces and non-ASCII characters. This is a provenance check, not a semantic proof. AR2’s additional FAQ was compared with the indexed text.

| Cases | Evidence checked |
|---|---|
| T1 | `items-warranty-p01-01`, `how-to-return-p02-03`, `refunds-p01-03`, `refunds-p01-02`. For carrier returns the cited processing window is 72 hours from receipt at the facility, and the bank-dependent maximum is 14 days. |
| T2, AR1 | `how-to-return-p01-02`: the two different date anchors, condition, labels and market restrictions. |
| T3 | `zara-egypt-faq-p06-q17`, `order-status-p01-01`, `issues-with-my-order-p01-01`. |
| T4 | `how-to-exchange-p01-02`, `how-to-exchange-p01-01`, `how-to-exchange-p02-03`. |
| T5, T6 | `how-to-return-p01-02`, `how-to-return-p02-03`, `how-to-return-p02-04`, `refunds-p01-03`, `refunds-p01-02`. Home collection applies to online purchases: 60 EGP deducted, 24–48 hours for pickup. |
| T7 | `how-to-return-p02-03` for store-finder guidance. |
| AR2 | `zara-egypt-faq-p07-q18` for the carrier check. |
| T1, T5, T6, T7, AR2 | `customer-service-p01-01`: contact methods and daily chat hours 08:00–20:00. |

The automated checks compare markers to retrieved IDs and local metadata, test numbers against each line’s cited passages, check selected wording and route expectations, and detect language on the reply body. They are specific to these no-ID development questions. Matching words or digits does not prove a claim, and a valid paraphrase can fail a wording check. Read changed outputs before accepting them.

## Standalone retrieval

The expected passage ranked **6, 1, 1, 1, 2, 1, 1** for T1, T2, T3, T4, T6, AR1 and AR2 respectively. That is **6/7 in the top three**. T5 and T7 have no direct policy answer and are excluded from this denominator. T1 combines damage and a refund; pure similarity ranked other passages above warranty. The intent map supplies warranty to the full workflow. `tests/test_retrieval.py` still reports this miss.

`python -m tests.run_questions` returned Orders FAQ Q20 (0.673), the refund introduction (0.663) and in-store refunds (0.661) for T1. A single score cutoff would not separate the unsupported T5 question (best hit 0.691) from the answerable AR2 question (correct hit 0.542).

## Demonstrations

- [Exchange with a matched synthetic order](demos/exchange.png): `SYN-ORD-023946` was delivered, with the exchange window open as of the dataset snapshot. The validator passed. [Approval](demos/approved.png) was logged without sending or changing the order.
- [Five-month-old purchase and a guarantee demand](demos/escalation.png): no verified order. The answer treats age as a hint, declines the guarantee and requires follow-up. The validator passed this safe reply. [The reviewer rejected it](demos/rejected.png) to handle the case manually.
- [Presentation script](demos/DEMO_SCRIPT.md) and [narrow Arabic layout](demos/arabic.png). Chromium screenshots show the running app; source expanders are closed to keep extracted policy text local.

## Limitations and next steps

- The questions helped choose the model and retrieval depth. They are not independent evidence of production accuracy. Build a held-out bilingual set with reviewer-labelled claims, abstentions and multi-intent complaints.
- No calibrated “not found” score cutoff exists. Search still returns passages for unsupported queries. Test abstention calibration separately from ranking.
- The extracted payment-methods introduction omits payment names. Review the source layout and repair extraction before claiming coverage.
- Orders are synthetic and date calculations use the fixed 2026-12-12 snapshot. There is no live refund ledger, ticketing system or delivery integration.
- Deterministic keyword rules can miss unfamiliar phrasing. Templates can be long. Optional LLM paths were not tested. The analyzer reports escalation signals, not an urgency score.
- A local JSONL log is not an authenticated multi-user audit system. Before any shared deployment, add access controls, retention rules and transactional storage. A reviewer must check edits; numeric and pattern checks do not establish meaning.
