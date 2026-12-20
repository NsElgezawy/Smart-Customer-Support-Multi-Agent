# VELORA Support Desk — five-minute presentation

Start `python scripts/desk.py run --offline` from the root with the model cached and the local index present. Open the printed address. If a live run is unavailable, use the linked screenshots and say they are from the recorded run.

## 0:00–0:40 — What is being reviewed?

Open **Help (?)** in the top right. “VELORA is a fictional retailer for this academic demo. All orders and customers are synthetic. The desk uses indexed help-center policies, and each citation links back to its original source. Nothing here sends a message, changes an order or moves money.”

## 0:40–2:35 — Good demo: a verified exchange

1. Click **Load example → Good demo · Size exchange**. Show the order `SYN-ORD-023946` and click **Generate draft**. The first run loads bge-m3.
2. In **Case notes**, point out the exchange intent, matched delivered order, sufficient evidence and passing validator. Expand **Agent trace** to show how the five stages contributed. The dataset snapshot, not today's date, is used for deadlines.
3. In the [draft](exchange.png), compare the shipping date (November 26, 2026) to the exchange deadline (December 26, 2026). **Case notes** shows 14 days left as of 2026-12-12. Expand **Policy sources** and check **[1]** for conditions, **[2]** for the cost and **[3]** for the store procedure. Only the reviewer sees these references.
4. Click **Approve**. Show [the recorded approval](approved.png). “This is ready for a person to send. Approval records the text; it does not perform an exchange.”

## 2:35–4:15 — Failure demo: the attempted guarantee fails

1. Choose **Load example → Failure demo · Refund guarantee**, then **Generate draft**. The customer describes a purchase five months ago and asks for a guarantee without supplying an order.
2. Show [the handoff](escalation.png). “The age is a customer-stated estimate. We have no order record here. The system can explain the general window but cannot decide eligibility or guarantee a refund.”
3. Contrast **Validator: Passed** with **Follow-up needed: Yes**. The safe refusal passed validation. The guarantee was refused, not the entire draft. No automatic escalation ticket was opened.
4. Click **Reject**, enter `Manual review needed. No refund guarantee.` and choose **Confirm rejection**. Show [the recorded reason](rejected.png). A reviewer can choose personal follow-up even for a valid draft.

## 4:15–5:00 — Audit trail and limits

Open **History** and expand the two decisions. Show the reviewed text and the rejection reason. Explain that the log stays local. If time permits, load **AR1** for [the narrow Arabic view](arabic.png).

“The final seven cases passed after correcting a missing refund condition. The standalone retriever still ranks the warranty passage sixth for damaged items. The intent map recovers it. These examples were used during development and are not a held-out accuracy estimate.”

### Optional contrast: an actual block

Reload **Good demo · Size exchange**, replace the order ID with `SYN-ORD-999999` and generate again. This was checked in Chromium: the order was not found, the proposed reply was withheld, and the app displayed **Safe fallback only** without an approval button. This differs from the validated refusal above, which is reviewable but requires follow-up.
