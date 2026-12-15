"""Agent 2 - Customer Context Agent.

Looks up the order in ``data/customers/customers.csv`` and computes the facts the
Resolution Agent needs (deadlines, lateness, refund method, special-category rules).

Guardrails built in:
  * ``scenario_tag`` (test-only column) is NEVER exposed to other agents.
  * If an order_id belongs to a different customer_id than the one supplied, nothing
    about the order is returned (lookup_status = "mismatch").
  * All date logic is "as of" the dataset snapshot date (see base.SNAPSHOT_DATE).

Output key: ``context``
    lookup_status : found | not_found | ambiguous | mismatch | no_identifier
    order         : raw order fields (no scenario_tag)  -- or None
    facts         : derived facts (see ``derive_facts``) -- or None
    candidates    : list of orders when ambiguous
    warnings      : list[str]
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from .base import Agent, RETURN_WINDOW_DAYS, ROOT, SNAPSHOT_DATE

CSV_PATH = ROOT / "data" / "customers" / "customers.csv"
HIDDEN_COLUMNS = ("scenario_tag",)  # test-only column, must never reach an agent


def _d(value) -> date | None:
    if value is None or (isinstance(value, float) and pd.isna(value)) or pd.isna(value):
        return None
    return date.fromisoformat(str(value))


def category_rule(product_name: str, category: str) -> dict | None:
    """Special return/exchange condition that applies to this product (policy: Special Return Conditions)."""
    name = (product_name or "").lower()
    if category == "Underwear":
        if name.startswith("men"):
            return {"code": "mens_underwear", "returnable": False}
        if name.startswith("women"):
            return {"code": "womens_underwear", "returnable": True}
        kids_ok = any(w in name for w in ("sock", "tights", "top", "bodysuit", "vest"))
        return {"code": "kids_underwear_ok" if kids_ok else "kids_underwear", "returnable": kids_ok}
    if category == "Swimwear":
        return {"code": "swimwear", "returnable": True}
    if category == "Fragrances":
        return {"code": "fragrance", "returnable": True}
    if category == "Cosmetics":
        return {"code": "cosmetics", "returnable": True}
    if category == "Accessories":
        return {"code": "accessories", "returnable": True}
    return None


def derive_facts(order: dict, as_of: date = SNAPSHOT_DATE) -> dict:
    """Pure function: order row -> facts used for decisions."""
    online = order["purchase_channel"] == "Online"
    status = order["order_status"]
    purchase, shipped = _d(order["purchase_date"]), _d(order["shipping_date"])
    est, delivered = _d(order["estimated_delivery_date"]), _d(order["delivery_date"])

    # --- return / exchange window: 30 days from shipping (online) or purchase (in-store)
    anchor = shipped if online else purchase
    deadline = anchor + timedelta(days=RETURN_WINDOW_DAYS) if anchor else None
    if status == "cancelled":
        window, days_left = "not_applicable", None
    elif deadline is None:
        window, days_left = "not_started", None
    else:
        days_left = (deadline - as_of).days
        window = "open" if days_left >= 0 else "expired"

    # --- delivery state
    days_late = overdue = 0
    if not online:
        delivery_state = "in_store"
    elif status == "cancelled":
        delivery_state = "cancelled"
    elif status == "delivered":
        days_late = max(0, (delivered - est).days)
        delivery_state = "delivered_late" if days_late > 0 else "delivered_on_time"
    else:  # processing / shipped
        overdue = max(0, (as_of - est).days) if est else 0
        base = "not_shipped" if status == "processing" else "in_transit"
        delivery_state = f"{base}_overdue" if overdue > 0 else f"{base}_on_time"

    payment = order["payment_method"]
    is_cod = payment == "Payment on Delivery (COD)"
    if not online:
        refund_method = "original_payment_method"      # Refunds -> REFUND OF AN IN-STORE PURCHASE
    elif is_cod:
        refund_method = "voucher_or_bank_transfer"     # COD -> Voucher Card or bank transfer
    else:
        refund_method = "original_or_voucher"          # card -> same method or Voucher Card

    return {
        "as_of": as_of.isoformat(),
        "channel": "online" if online else "in_store",
        "status": status,
        "days_since_purchase": (as_of - purchase).days if purchase else None,
        "days_since_delivery": (as_of - delivered).days if delivered else None,
        "return_deadline": deadline.isoformat() if deadline else None,
        "return_window": window,                # open | expired | not_started | not_applicable
        "days_left_to_return": days_left,
        "delivery_state": delivery_state,
        "days_late": days_late,                 # delivered orders
        "days_overdue": overdue,                # not-yet-delivered orders
        "category_rule": category_rule(order["product_name"], order["product_category"]),
        "payment_method": payment,
        "is_cod": is_cod,
        "refund_method": refund_method,
        "is_discounted": bool(order["is_discounted"]),
        "is_split_shipment": int(order["shipment_count"]) > 1,
        "delivery_method": order["delivery_method"],
        "cancellable_status": {"processing": True, "shipped": False, "delivered": False,
                               "cancelled": False, "completed": False}.get(status),
    }


class CustomerContextAgent(Agent):
    name = "customer_context"

    def __init__(self, csv_path: Path | str | None = None, as_of: date = SNAPSHOT_DATE):
        self.csv_path = Path(csv_path) if csv_path else CSV_PATH
        self.as_of = as_of
        self._df: pd.DataFrame | None = None

    @property
    def df(self) -> pd.DataFrame:
        if self._df is None:
            df = pd.read_csv(self.csv_path, dtype=str, keep_default_na=True)
            df = df.drop(columns=[c for c in HIDDEN_COLUMNS if c in df.columns])
            for col in ("quantity", "is_discounted", "item_total_egp", "shipping_fee_egp",
                        "cod_fee_egp", "order_total_egp", "shipment_count"):
                df[col] = pd.to_numeric(df[col]).astype(int)
            self._df = df
        return self._df

    # ------------------------------------------------------------------
    @staticmethod
    def _row_to_order(row: pd.Series) -> dict:
        out = {}
        for k, v in row.items():
            out[k] = None if (not isinstance(v, (int, float)) and pd.isna(v)) else (v.item() if hasattr(v, "item") else v)
        return out

    def lookup(self, order_id: str | None, customer_id: str | None) -> dict:
        df = self.df
        warnings: list[str] = []

        if order_id:
            hit = df[df["order_id"] == order_id.upper()]
            if hit.empty:
                return {"lookup_status": "not_found", "order": None, "facts": None,
                        "candidates": [], "warnings": [f"order {order_id} not found"]}
            order = self._row_to_order(hit.iloc[0])
            if customer_id and order["customer_id"] != customer_id.upper():
                # Do not reveal anything about someone else's order.
                return {"lookup_status": "mismatch", "order": None, "facts": None,
                        "candidates": [], "warnings": ["order does not belong to the given customer"]}
            return self._found(order, warnings)

        if customer_id:
            mine = df[df["customer_id"] == customer_id.upper()].sort_values("purchase_date", ascending=False)
            if mine.empty:
                return {"lookup_status": "not_found", "order": None, "facts": None,
                        "candidates": [], "warnings": [f"customer {customer_id} not found"]}
            if len(mine) == 1:
                return self._found(self._row_to_order(mine.iloc[0]), warnings)
            cands = [{"order_id": r.order_id, "purchase_date": r.purchase_date,
                      "product_name": r.product_name, "order_status": r.order_status}
                     for r in mine.head(5).itertuples()]
            return {"lookup_status": "ambiguous", "order": None, "facts": None,
                    "candidates": cands, "warnings": ["customer has several orders; order_id needed"]}

        return {"lookup_status": "no_identifier", "order": None, "facts": None,
                "candidates": [], "warnings": []}

    def _found(self, order: dict, warnings: list[str]) -> dict:
        return {"lookup_status": "found", "order": order,
                "facts": derive_facts(order, self.as_of), "candidates": [], "warnings": warnings}

    MESSAGES = {
        "found": "Order data found.",
        "not_found": "DATA UNAVAILABLE: no matching order/customer in the dataset.",
        "ambiguous": "DATA UNAVAILABLE: several orders match; an order id is needed.",
        "mismatch": "DATA UNAVAILABLE: order could not be verified for this customer.",
        "no_identifier": "DATA UNAVAILABLE: no order id or customer id was provided.",
    }

    def run(self, state: dict) -> dict:
        analysis = state.get("analysis", {})
        order_id = state.get("order_id") or analysis.get("order_id")
        customer_id = state.get("customer_id") or analysis.get("customer_id")
        ctx = self.lookup(order_id, customer_id)
        ctx["data_available"] = ctx["lookup_status"] == "found"
        ctx["status_message"] = self.MESSAGES[ctx["lookup_status"]]   # explicit, never invented
        return {"context": ctx}
