import sys, datetime as dt
import numpy as np, pandas as pd
sys.path.insert(0, "scripts")
from generate_customers import BASE_PRICE, CAT_OF, SNAP, FREE_OVER, HOME_FEE, DROP_FEE, COD_FEE, OLIST_REFERENCE, is_wd

df = pd.read_csv("data/customers/customers.csv", keep_default_na=False, dtype=str)
res = []   # (check, passed, detail)
def chk(name, ok, detail=""): res.append((name, bool(ok), detail))
num = ["quantity","is_discounted","item_total_egp","shipping_fee_egp","cod_fee_egp","order_total_egp","shipment_count"]
for c in num: df[c] = pd.to_numeric(df[c])
dc = ["purchase_date","shipping_date","estimated_delivery_date","delivery_date"]
for c in dc: df[c + "_d"] = pd.to_datetime(df[c].replace("", np.nan), format="%Y-%m-%d", errors="raise")
fmt_ok = all(df[c].eq("").all() or df.loc[df[c] != "", c].str.fullmatch(r"\d{4}-\d{2}-\d{2}").all() for c in dc)
SN = pd.Timestamp(SNAP)

chk("Row count == 25,000", len(df) == 25000, f"{len(df):,}")
chk("Columns (20 expected)", df.shape[1] - 4 == 20, ", ".join(df.columns[:20]))
chk("order_id unique", df.order_id.is_unique, f"{df.order_id.nunique():,} unique")
chk("order_id / customer_id carry synthetic prefix", df.order_id.str.startswith("SYN-ORD-").all() and df.customer_id.str.startswith("CUST-").all())
req = ["customer_id","order_id","purchase_date","purchase_channel","order_status","delivery_method","payment_method","product_name","product_category","quantity","is_discounted","item_total_egp","shipping_fee_egp","cod_fee_egp","order_total_egp","shipment_count","scenario_tag"]
chk("No missing values in always-required columns", all((df[c] != "").all() if df[c].dtype == object else df[c].notna().all() for c in req))
chk("Date format YYYY-MM-DD", fmt_ok)

on = df.purchase_channel == "Online"; ins = ~on
st = df.order_status
chk("Statuses valid", st.isin(["delivered","shipped","processing","cancelled","completed"]).all(), str(st.value_counts().to_dict()))
chk("In-store rows: completed, no shipping/est/delivery dates, 0 shipments", (ins & (st == "completed")).sum() == ins.sum() and (df.loc[ins, ["shipping_date","estimated_delivery_date","delivery_date"]] == "").all().all() and (df.loc[ins, "shipment_count"] == 0).all())
chk("Online rows always have estimated_delivery_date", (df.loc[on, "estimated_delivery_date"] != "").all())
chk("delivery_date present iff status == delivered", ((df.delivery_date != "") == (st == "delivered")).all())
chk("shipping_date present iff status in (shipped, delivered)", ((df.shipping_date != "") == st.isin(["shipped","delivered"])).all())
chk("shipment_count: 0 if not shipped/delivered, else >=1", ((df.shipment_count == 0) == ~st.isin(["shipped","delivered"])).all())
chk("shipment_count <= quantity and >1 only if quantity>=2", (df.shipment_count <= np.maximum(df.quantity, 1)).all() and (df.loc[df.shipment_count > 1, "quantity"] >= 2).all())
chk("purchase_date <= snapshot (2026-12-12)", (df.purchase_date_d <= SN).all(), f"range {df.purchase_date.min()} .. {df.purchase_date.max()}")
s = df.shipping_date_d.notna()
chk("purchase <= shipping", (df.loc[s, "shipping_date_d"] >= df.loc[s, "purchase_date_d"]).all())
d_ = df.delivery_date_d.notna()
chk("shipping <= delivery", (df.loc[d_, "delivery_date_d"] >= df.loc[d_, "shipping_date_d"]).all())
chk("delivery_date <= snapshot; shipping_date <= snapshot", (df.loc[d_, "delivery_date_d"] <= SN).all() and (df.loc[s, "shipping_date_d"] <= SN).all())
e_ = df.estimated_delivery_date_d.notna()
chk("estimated_delivery_date >= purchase_date + 2 days", (df.loc[e_, "estimated_delivery_date_d"] - df.loc[e_, "purchase_date_d"]).dt.days.ge(2).all())
chk("shipping/delivery on working days (assumed Sun-Thu)", all(is_wd(x.date()) for x in df.loc[s, "shipping_date_d"]) and all(is_wd(x.date()) for x in df.loc[d_, "delivery_date_d"]))
chk("shipped rows: no delivery date, shipping_date <= snapshot", ((st == "shipped") & ~d_).sum() == (st == "shipped").sum())

# money
chk("order_total = item_total + shipping_fee + cod_fee (all rows)", (df.order_total_egp == df.item_total_egp + df.shipping_fee_egp + df.cod_fee_egp).all())
chk("All money values >= 0 and item_total > 0", (df[["item_total_egp","shipping_fee_egp","cod_fee_egp","order_total_egp"]] >= 0).all().all() and (df.item_total_egp > 0).all())
exp_fee = np.where(df.delivery_method.eq("Home Delivery"), HOME_FEE, np.where(df.delivery_method.eq("Drop Point Delivery"), DROP_FEE, 0))
free = (df.is_discounted == 0) & (df.item_total_egp > FREE_OVER) & df.delivery_method.isin(["Home Delivery","Drop Point Delivery"])
exp_fee = np.where(free, 0, exp_fee)
chk("Shipping fee rule (89 home / 69 drop / 0 store & in-store; free if non-discounted > 3,999)", (df.shipping_fee_egp == exp_fee).all(), f"free-shipping rows: {int(free.sum())}")
chk("COD fee = 49 only for Payment on Delivery", (df.cod_fee_egp == np.where(df.payment_method.eq("Payment on Delivery (COD)"), COD_FEE, 0)).all())
chk("COD only with Home Delivery", df.loc[df.payment_method.str.startswith("Payment on"), "delivery_method"].eq("Home Delivery").all())
chk("Online payments in {Visa, Mastercard, COD, Voucher Card}; in-store in {Visa, Mastercard, Cash}", df.loc[on, "payment_method"].isin(["Visa","Mastercard","Payment on Delivery (COD)","Voucher Card"]).all() and df.loc[ins, "payment_method"].isin(["Visa","Mastercard","Cash"]).all())
chk("Delivery methods valid per channel", df.loc[on, "delivery_method"].isin(["Home Delivery","Ship to Zara Store","Drop Point Delivery"]).all() and (df.loc[ins, "delivery_method"] == "In-Store Purchase").all())
chk("product_name -> category consistent with catalogue", all(CAT_OF.get(n) == c for n, c in zip(df.product_name, df.product_category)))
unit = df.item_total_egp / df.quantity
base = df.product_name.map(BASE_PRICE)
chk("item_total divisible by quantity; unit price within 0.3x-2.0x of catalogue base", ((df.item_total_egp % df.quantity) == 0).all() and unit.div(base).between(0.3, 2.0).all(), f"unit/base range {unit.div(base).min():.2f}-{unit.div(base).max():.2f}")
chk("quantity in 1..4", df.quantity.between(1, 4).all())
chk("is_discounted in {0,1}", df.is_discounted.isin([0, 1]).all())

# edge cases
E = df[df.scenario_tag != "standard"]
tags = E.scenario_tag.value_counts()
chk("Edge-case tags present (>=14 tags, all with rows)", len(tags) >= 14, f"{len(tags)} tags / {len(E)} rows")
def sub(t): return df[df.scenario_tag == t]
win = lambda r: (SN - r.shipping_date_d).dt.days
ok = (sub("discounted_underwear_womens").pipe(lambda x: (x.product_category.eq("Underwear") & x.product_name.str.startswith("Women") & x.is_discounted.eq(1) & x.order_status.eq("delivered") & (win(x) <= 30)).all())
   and sub("discounted_underwear_mens").pipe(lambda x: (x.product_category.eq("Underwear") & x.product_name.str.startswith("Men") & x.is_discounted.eq(1)).all())
   and sub("fragrance_return").pipe(lambda x: (x.product_category.eq("Fragrances") & x.order_status.eq("delivered") & (win(x) <= 30)).all())
   and sub("swimwear_return").pipe(lambda x: (x.product_category.eq("Swimwear") & x.order_status.eq("delivered")).all())
   and sub("unsupported_refund_expired_window").pipe(lambda x: (x.order_status.eq("delivered") & (win(x) > 30)).all())
   and sub("cod_return_refund_method").pipe(lambda x: (x.payment_method.str.startswith("Payment on") & x.order_status.eq("delivered")).all())
   and sub("delayed_order_in_transit").pipe(lambda x: (x.order_status.eq("shipped") & ((SN - x.estimated_delivery_date_d).dt.days >= 7)).all())
   and sub("delivered_late_9plus_days").pipe(lambda x: ((x.delivery_date_d - x.estimated_delivery_date_d).dt.days >= 9).all())
   and sub("cancel_before_shipping").order_status.eq("processing").all() and sub("cancelled_order_refund_inquiry").order_status.eq("cancelled").all()
   and sub("split_shipment_in_transit").pipe(lambda x: (x.shipment_count.ge(2) & x.order_status.eq("shipped")).all())
   and sub("in_store_return_window").pipe(lambda x: (x.purchase_channel.eq("In-Store") & ((SN - x.purchase_date_d).dt.days <= 30)).all())
   and sub("free_shipping_threshold_nondiscounted").pipe(lambda x: (x.shipping_fee_egp.eq(0) & x.item_total_egp.gt(FREE_OVER)).all())
   and sub("free_shipping_threshold_discounted").pipe(lambda x: (x.shipping_fee_egp.eq(HOME_FEE) & x.item_total_egp.gt(FREE_OVER)).all()))
chk("Edge cases satisfy the policy condition they were designed for", ok)

# ---------- report ----------
L = []; P = L.append
P("# customers.csv - Validation Report\n")
P("**All records are SYNTHETIC** (not real ZARA transactions or people). Snapshot date: 2026-12-12.\n")
P("## 0. Method notes and assumptions\n")
P("- **Olist reference:** the Olist CSVs could not be downloaded in the build environment (no network / Kaggle login). Reference values come from aggregates published in public analyses of the Olist dataset (see section 2), not from inspecting the raw files. No Olist rows or IDs were copied. Faker was not available offline; it was not needed because the schema contains no names or contact data (IDs are random `CUST-`/`SYN-ORD-` codes).")
P("- **From Olist (statistical shape):** late-delivery rate (~7%), late-size mix, quantity per order (~1.13), payment mix (card / boleto / voucher mapped to Visa+Mastercard / COD / Voucher Card), cancellation rate (~1.2% online), stale in-transit orders, day-of-week and November seasonality, right-skewed prices.")
P("- **From collected ZARA Egypt policies:** delivery methods and fees (home 89 EGP, drop point 69 EGP, store pickup free, free over 3,999 EGP for non-discounted items only), COD fee 49 EGP, payment methods (Visa, Mastercard, Payment on Delivery, Voucher Card), 2-12 working-day promise, working-day-only deliveries.")
P("- **Synthetic assumptions (not from Olist or ZARA):** online/in-store split (75/25); delivery-method split; discount rates and timing; all product names and prices (plausible, not real ZARA prices); in-store payment methods (incl. Cash); Sun-Thu working days; repeat-customer rate; one product per row, so `shipment_count` > 1 only occurs when `quantity` >= 2; `cod_fee_egp` is an added column so that `order_total_egp` stays checkable; whole-EGP amounts; for split orders `shipping_date` = first shipment and `delivery_date` = last delivery.")
P("- **Interpretation:** 'free over 3,999 EGP only for non-discounted items' is applied as: free when the item is not discounted and its total exceeds 3,999 EGP.\n")
P("## 1. Integrity checks\n"); P("| # | Check | Result | Detail |\n|---|---|---|---|")
for i, (n, o, d) in enumerate(res, 1): P(f"| {i} | {n} | {'PASS' if o else '**FAIL**'} | {d} |")
P(f"\n**{sum(o for _, o, _ in res)} / {len(res)} checks passed.**\n")

def pct(s): return (s.value_counts(normalize=True) * 100).round(1)
P("## 2. Distributions (generated vs Olist reference)\n")
dl = df[df.order_status == "delivered"].copy()
dl["late"] = (dl.delivery_date_d - dl.estimated_delivery_date_d).dt.days
dl["trans"] = (dl.delivery_date_d - dl.purchase_date_d).dt.days
late = dl[dl.late > 0]
bk = pd.cut(late.late, [0, 3, 7, 999], labels=["1-3d", "4-7d", "8d+"]).value_counts(normalize=True).sort_index() * 100
o = df[on]
P("| Metric | Generated | Olist reference (published analyses) |\n|---|---|---|")
P(f"| Online orders: delivered / shipped / cancelled / processing | {', '.join(f'{k} {v}%' for k, v in pct(o.order_status).items())} | delivered 97.0%, shipped 1.1%, canceled 0.6% (+0.6% unavailable) - Olist is a finished historical snapshot, so no 'processing' |")
P(f"| Late % of delivered | {(dl.late > 0).mean() * 100:.1f}% | 6.8% - 8.1% |")
P(f"| Late-delivery size mix (1-3d / 4-7d / 8d+) | {bk.iloc[0]:.0f}% / {bk.iloc[1]:.0f}% / {bk.iloc[2]:.0f}% | 29% / 27% / 44% |")
P(f"| Avg purchase-to-delivery (calendar days) | {dl.trans.mean():.1f} (mode {int(dl.trans.mode()[0])}) | 12.1 - 12.5 (mode 7); ZARA is domestic with a 2-12 working-day promise, so shorter is intended |")
P(f"| Payment mix, online (Visa+Mastercard / COD / Voucher) | {pct(o.payment_method).get('Visa',0)+pct(o.payment_method).get('Mastercard',0):.1f}% / {pct(o.payment_method).get('Payment on Delivery (COD)',0):.1f}% / {pct(o.payment_method).get('Voucher Card',0):.1f}% | credit+debit card 75.4% / boleto 19.0% / voucher 5.6% (mapped as analogues) |")
P(f"| Avg quantity per order | {df.quantity.mean():.2f} | 1.13 items per order |")
per = df.customer_id.value_counts()
P(f"| Customers / customers with >1 order | {len(per):,} / {(per > 1).mean() * 100:.1f}% | Olist repeat ~3% (deliberately raised: fashion retail repeat purchase is higher; synthetic assumption) |")
P("\n### Status (all rows)\n"); P(pct(st).to_frame("%").to_markdown())
P("\n### Purchase channel\n"); P(pct(df.purchase_channel).to_frame("%").to_markdown())
P("\n### Delivery method\n"); P(pct(df.delivery_method).to_frame("%").to_markdown())
P("\n### Payment method (all rows)\n"); P(pct(df.payment_method).to_frame("%").to_markdown())
P("\n### Product category\n"); P(pct(df.product_category).to_frame("%").to_markdown())
P(f"\n### Other\n- Discounted share: {df.is_discounted.mean() * 100:.1f}%\n- shipment_count: {df.shipment_count.value_counts().sort_index().to_dict()}\n- Total order value: {df.order_total_egp.sum():,} EGP; mean order {df.order_total_egp.mean():,.0f} EGP; median {df.order_total_egp.median():,.0f} EGP")
P("\n## 3. Missing values (empty cells)\n"); 
mv = {c: int((df[c] == "").sum()) for c in dc}
P("| Column | Empty | Why |\n|---|---|---|")
P(f"| shipping_date | {mv['shipping_date']:,} | in-store, processing, cancelled |"); P(f"| estimated_delivery_date | {mv['estimated_delivery_date']:,} | in-store only |"); P(f"| delivery_date | {mv['delivery_date']:,} | not delivered (in-store, processing, shipped, cancelled) |"); P("| all other columns | 0 | - |")
P("\n## 4. Designed edge cases (`scenario_tag`)\n"); P("| scenario_tag | Rows |\n|---|---|")
for t, n in tags.items(): P(f"| {t} | {n} |")
P(f"| **Total** | **{len(E)}** |\n| standard (sampled) | {len(df) - len(E):,} |")
open("data/customers/customers_validation_report.md", "w").write("\n".join(L) + "\n")
print("\n".join(f"{'PASS' if o else 'FAIL'}  {n}  {d}" for n, o, d in res))
