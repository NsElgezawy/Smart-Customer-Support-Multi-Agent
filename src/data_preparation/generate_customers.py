"""
Synthetic customer/order generator for the ZARA Egypt Smart Customer Support project.
ALL RECORDS ARE SYNTHETIC - not real ZARA transactions, not real people.

Olist (Brazilian E-Commerce, Kaggle) is used ONLY as a statistical reference, via
aggregates published in public analyses (see OLIST_REFERENCE below). No Olist row,
ID or personal data is copied.  Fields Olist lacks (discounts, channel, ZARA
delivery methods, COD fee, categories, prices ...) are SYNTHETIC ASSUMPTIONS.
"""
import datetime as dt
import numpy as np
import pandas as pd

SEED = 20261212
SNAP = dt.date(2026, 12, 12)        # dataset "today" (snapshot date)
START = dt.date(2025, 1, 1)
N_TOTAL = 25_000
rng = np.random.default_rng(SEED)

# ---------------- Olist reference parameters (published aggregates) ----------------
OLIST_REFERENCE = {
    "orders": 99_441, "customers_unique": 96_096,
    "status_delivered_pct": 97.0, "status_shipped_pct": 1.1, "status_canceled_pct": 0.63,
    "late_pct_of_delivered": (6.77, 8.11),
    "avg_delivery_days": (12.09, 12.5), "mode_delivery_days": 7,
    "late_bucket_counts": {"1-3d": 1852, "4-7d": 1748, "8d+": 2781},
    "payment_share_pct": {"credit_card": 73.9, "boleto": 19.0, "voucher": 5.6, "debit_card": 1.5},
    "items_per_order": 1.13, "repeat_customer_pct": 3.0,
    "handoff_median_days": (1.8, 2.14), "promise_vs_actual": "median ~10 days actual vs ~23 days promised",
}

# ---------------- ZARA Egypt policy facts (collected pages) ----------------
HOME_FEE, DROP_FEE, COD_FEE, FREE_OVER = 89, 69, 49, 3999
# ASSUMPTION: Egypt weekend = Friday/Saturday -> working days Sun-Thu
def is_wd(d): return d.weekday() not in (4, 5)
def roll(d):
    while not is_wd(d): d += dt.timedelta(days=1)
    return d
def add_wd(d, n):
    cur, c = d, 0
    while c < n:
        cur += dt.timedelta(days=1)
        if is_wd(cur): c += 1
    return roll(cur)

HOME, STORE, DROP, INSTORE = "Home Delivery", "Ship to Zara Store", "Drop Point Delivery", "In-Store Purchase"
VISA, MC, COD, VOUCH, CASH = "Visa", "Mastercard", "Payment on Delivery (COD)", "Voucher Card", "Cash"

# ---------------- Synthetic product catalogue (generic names; plausible, NOT real ZARA prices) ----------------
CAT = {
 "Clothing": [("Women's Basic Cotton T-Shirt",590),("Women's Ribbed Knit Top",690),("Women's Linen Blend Shirt",1290),
  ("Women's Satin Midi Dress",1990),("Women's Printed Summer Dress",1590),("Women's High-Waist Straight Jeans",1890),
  ("Women's Wide-Leg Trousers",1590),("Women's Pleated Mini Skirt",1090),("Women's Oversized Blazer",2790),
  ("Women's Wool Blend Coat",4990),("Women's Knit Cardigan",1490),("Women's Puffer Jacket",3490),
  ("Women's Faux Leather Jacket",3290),("Women's Hooded Sweatshirt",1190),("Men's Slim Fit Jeans",1790),
  ("Men's Cotton Polo Shirt",890),("Men's Oxford Shirt",1290),("Men's Chino Trousers",1490),
  ("Men's Wool Blend Overcoat",5490),("Men's Crewneck Sweater",1390),("Men's Bomber Jacket",2690),
  ("Men's Jogger Pants",1190),("Men's Suit Blazer",3490),("Men's Graphic T-Shirt",690),
  ("Kids' Cotton T-Shirt",390),("Kids' Denim Jacket",990),("Kids' Jogger Set",890),("Girls' Floral Dress",890),
  ("Boys' Hooded Sweatshirt",790),("Baby Bodysuit Set",590)],
 "Footwear": [("Women's Leather Ankle Boots",3490),("Women's Block Heel Sandals",1990),("Women's Ballet Flats",1490),
  ("Women's Platform Sneakers",2490),("Men's Leather Loafers",3290),("Men's Casual Sneakers",2490),
  ("Men's Chelsea Boots",3990),("Men's Slides",790),("Kids' Sneakers",1290),("Kids' Sandals",790)],
 "Bags": [("Women's Leather Shoulder Bag",2990),("Mini Crossbody Bag",1790),("Canvas Tote Bag",2290),
  ("Canvas Backpack",1590),("Men's Messenger Bag",2490),("Kids' Backpack",890)],
 "Accessories": [("Leather Belt",790),("Wool Scarf",890),("Knit Beanie",490),("Metal Frame Sunglasses",990),
  ("Gold-Tone Earrings",390),("Pendant Necklace",490),("Leather Wallet",890),("Baseball Cap",490),
  ("Silk Scarf",790),("Hair Clips Set",290)],
 "Swimwear": [("Women's One-Piece Swimsuit",1190),("Women's Bikini Top",590),("Women's Bikini Bottom",590),
  ("Men's Swim Shorts",790),("Kids' Swim Trunks",490),("Girls' Swimsuit",590)],
 "Underwear": [("Women's Lace Briefs",290),("Women's Seamless Bra",490),("Women's Cotton Briefs (3-Pack)",590),
  ("Women's Sports Bra",590),("Women's Tights",290),("Men's Cotton Boxer Briefs (2-Pack)",590),
  ("Men's Boxer Shorts",390),("Men's Undershirt (3-Pack)",590),("Men's Socks (3-Pack)",390),
  ("Kids' Cotton Socks (5-Pack)",290),("Kids' Cotton Briefs (5-Pack)",390),("Kids' Cotton Vest",190)],
 "Fragrances": [("Women's Eau de Parfum 100 ml",1790),("Men's Eau de Toilette 100 ml",1390),
  ("Unisex Eau de Parfum 50 ml",1290),("Body Mist 200 ml",690),("Kids' Cologne 100 ml",890),
  ("Fragrance Gift Set",1990),("Eau de Parfum 30 ml",790)],
 "Cosmetics": [("Matte Lipstick",590),("Liquid Foundation",890),("Eyeshadow Palette",1190),("Mascara",590),
  ("Nail Polish",290),("Lip Gloss",390),("Cream Blush",690)],
}
CAT_BASE_W = {"Clothing":52,"Footwear":12,"Bags":7,"Accessories":9,"Swimwear":3,"Underwear":8,"Fragrances":6,"Cosmetics":3}
ITEM_W = {c: rng.lognormal(0, 0.6, len(v)) for c, v in CAT.items()}     # skewed item popularity (Olist-like concentration)
BASE_PRICE = {n: p for v in CAT.values() for n, p in v}
CAT_OF = {n: c for c, v in CAT.items() for n, _ in v}

def month_cat_probs(m):
    w = dict(CAT_BASE_W)
    if m in (6,7,8): w["Swimwear"] *= 2.2
    elif m in (4,5,9): w["Swimwear"] *= 1.3
    else: w["Swimwear"] *= 0.3
    if m in (12,2): w["Fragrances"] *= 1.4; w["Cosmetics"] *= 1.3
    cats = list(w); p = np.array([w[c] for c in cats], float)
    return cats, p / p.sum()
CATPROBS = {m: month_cat_probs(m) for m in range(1, 13)}

def round_price(x):
    return max(90, int(round(x / 100.0)) * 100 - 10)

def unit_price(name, d):
    f = 1 + 0.10 * (d - START).days / 700.0                 # mild price drift over time (assumption)
    return round_price(BASE_PRICE[name] * f * rng.lognormal(0, 0.10))

# ---------------- sampling helpers ----------------
MONTHS = pd.period_range(START, SNAP, freq="M")
SEAS = {1:1.0,2:.95,3:1.0,4:.95,5:1.0,6:1.0,7:1.0,8:1.0,9:.95,10:1.0,11:1.7,12:1.2}   # Nov peak (Olist Black Friday spike)
DOW = {0:1.1,1:1.1,2:1.0,3:1.0,4:.95,5:.8,6:.95}          # Olist: Mon/Tue peak, Saturday lowest
day_list = [START + dt.timedelta(days=i) for i in range((SNAP - START).days + 1)]
day_w = np.array([(1 + 0.04 * ((d.year - 2025) * 12 + d.month - 1)) * SEAS[d.month] * DOW[d.weekday()] for d in day_list])
day_p = day_w / day_w.sum()

def sample_date(): return day_list[rng.choice(len(day_list), p=day_p)]

def sample_item(d):
    cats, p = CATPROBS[d.month]; c = cats[rng.choice(len(cats), p=p)]
    w = ITEM_W[c]; i = rng.choice(len(w), p=w / w.sum()); return CAT[c][i][0]

def discount_flag(d, cat):
    p = 0.28 * {1:1.6,7:1.5,8:1.5,11:1.7}.get(d.month, 0.85)
    if cat in ("Fragrances", "Cosmetics"): p *= 0.6
    return int(rng.random() < min(p, 0.75))

def sample_qty():
    return int(rng.choice([1,2,3,4], p=[.895,.085,.015,.005]))       # mean ~1.13 items/order (Olist)

N_EST_P = np.array([3,8,12,15,15,14,11,8,6,4,4], float); N_EST_P /= N_EST_P.sum()   # 2..12 working days (policy range)
def draw_n_est(): return int(rng.choice(np.arange(2, 13), p=N_EST_P))

def late_days():
    b = rng.choice(3, p=np.array([1852, 1748, 2781]) / 6381)          # Olist late-bucket proportions
    return int(rng.integers(1, 4)) if b == 0 else int(rng.integers(4, 8)) if b == 1 else 8 + min(int(rng.exponential(7)), 35)

def shipping_fee(method, disc, item_total):
    if method == HOME: fee = HOME_FEE
    elif method == DROP: fee = DROP_FEE
    else: return 0
    return 0 if (not disc and item_total > FREE_OVER) else fee

def money(name, qty, disc, d, method, payment, dpct=None):
    u = unit_price(name, d)
    if disc:
        dpct = dpct if dpct is not None else float(rng.choice([.2,.3,.4,.5], p=[.3,.3,.25,.15]))
        u = max(90, int(round(u * (1 - dpct) / 10.0)) * 10)
    item = u * qty
    ship = shipping_fee(method, disc, item)
    cod = COD_FEE if payment == COD else 0
    return item, ship, cod, item + ship + cod

# ---------------- base orders ----------------
def make_base_row():
    d = sample_date(); name = sample_item(d); cat = CAT_OF[name]; qty = sample_qty()
    disc = discount_flag(d, cat)
    online = rng.random() < 0.75
    if not online:
        pay = rng.choice([VISA, MC, CASH], p=[.45, .35, .20]); method = INSTORE
        item, ship, cod, tot = money(name, qty, disc, d, method, pay)
        return dict(purchase_date=d, purchase_channel="In-Store", shipping_date=None, estimated_delivery_date=None,
                    delivery_date=None, order_status="completed", delivery_method=method, payment_method=pay,
                    product_name=name, product_category=cat, quantity=qty, is_discounted=disc, item_total_egp=item,
                    shipping_fee_egp=ship, cod_fee_egp=cod, order_total_egp=tot, shipment_count=0, scenario_tag="standard")
    pay = rng.choice([VISA, MC, COD, VOUCH], p=[.41, .344, .19, .056])   # Olist: card 75.4 / boleto 19 / voucher 5.6
    method = HOME if pay == COD else rng.choice([HOME, STORE, DROP], p=[.53, .31, .16])
    split = qty >= 2 and rng.random() < 0.22
    sc = int(rng.integers(2, min(qty, 3) + 1)) if split else 1
    n_est = int(rng.integers(6, 13)) if split else draw_n_est()
    est = add_wd(d, n_est)
    handoff = min(1 + int(rng.poisson(0.8)), n_est - 1)
    ship = add_wd(d, handoff)
    if rng.random() < 0.075: deliv = roll(est + dt.timedelta(days=late_days()))
    else:
        tot_wd = max(handoff + 1, min(n_est, int(round(n_est * rng.beta(7, 3)))))
        deliv = add_wd(d, tot_wd)
    if rng.random() < 0.013:
        status, ship, deliv, sc = "cancelled", None, None, 0
    elif ship > SNAP:
        status, ship, deliv, sc = "processing", None, None, 0
    elif deliv > SNAP:
        status, deliv = "shipped", None
    elif d <= SNAP - dt.timedelta(days=45) and rng.random() < 0.0035:
        status, deliv = "shipped", None                    # stale/lost-in-transit (Olist: stale 'shipped' orders)
    else:
        status = "delivered"
    item, fee, cod, tot = money(name, qty, disc, d, method, pay)
    return dict(purchase_date=d, purchase_channel="Online", shipping_date=ship, estimated_delivery_date=est,
                delivery_date=deliv, order_status=status, delivery_method=method, payment_method=pay,
                product_name=name, product_category=cat, quantity=qty, is_discounted=disc, item_total_egp=item,
                shipping_fee_egp=fee, cod_fee_egp=cod, order_total_egp=tot, shipment_count=sc, scenario_tag="standard")

# ---------------- designed edge cases (scenario_tag) ----------------
EDGE = []
def mk(tag, name, qty=1, disc=0, channel="Online", method=HOME, pay=VISA, purchase=None, ship=None, est=None,
       deliv=None, status="delivered", sc=1, dpct=None):
    d = purchase; item, fee, cod, tot = money(name, qty, disc, d, method, pay, dpct)
    if channel == "In-Store": method, ship, est, deliv, status, sc, fee = INSTORE, None, None, None, "completed", 0, 0; tot = item + cod
    EDGE.append(dict(purchase_date=d, purchase_channel=channel, shipping_date=ship, estimated_delivery_date=est,
        delivery_date=deliv, order_status=status, delivery_method=method, payment_method=pay, product_name=name,
        product_category=CAT_OF[name], quantity=qty, is_discounted=disc, item_total_egp=item, shipping_fee_egp=fee,
        cod_fee_egp=cod, order_total_egp=tot, shipment_count=sc, scenario_tag=tag))

def delivered_recent(k_lo, k_hi):
    ship = roll(SNAP - dt.timedelta(days=int(rng.integers(k_lo, k_hi + 1))))
    purchase = ship - dt.timedelta(days=int(rng.integers(1, 3)))
    deliv = add_wd(ship, int(rng.integers(1, 4)))
    est = add_wd(deliv, int(rng.integers(0, 3)))
    assert deliv <= SNAP and purchase <= ship <= deliv <= est
    return purchase, ship, est, deliv
PAYS = [VISA, MC, COD, VOUCH]
def pay_for(method): return COD if False else str(rng.choice([VISA, MC, VOUCH]))

for _ in range(6):   # A: overdue, still "shipped"
    p = SNAP - dt.timedelta(days=int(rng.integers(20, 31))); n = int(rng.integers(5, 9))
    est = add_wd(p, n); ship = add_wd(p, int(rng.integers(1, 3)))
    assert est < SNAP - dt.timedelta(days=7)
    mk("delayed_order_in_transit", sample_item(p), purchase=p, ship=ship, est=est, deliv=None, status="shipped",
       pay=str(rng.choice([VISA, MC, COD])), method=HOME)
for _ in range(6):   # B: delivered 9-16 days late
    p = SNAP - dt.timedelta(days=int(rng.integers(40, 61))); est = add_wd(p, int(rng.integers(5, 9)))
    ship = add_wd(p, int(rng.integers(1, 3))); dl = roll(est + dt.timedelta(days=int(rng.integers(9, 17))))
    assert dl <= SNAP
    mk("delivered_late_9plus_days", sample_item(p), purchase=p, ship=ship, est=est, deliv=dl, pay=str(rng.choice(PAYS[:3])))
def pick(prefix_list): return str(rng.choice(prefix_list))
WU = [n for n in BASE_PRICE if CAT_OF[n] == "Underwear" and n.startswith("Women's")]
MU = [n for n in BASE_PRICE if CAT_OF[n] == "Underwear" and n.startswith("Men's")]
FR = [n for n in BASE_PRICE if CAT_OF[n] == "Fragrances"]; SW = [n for n in BASE_PRICE if CAT_OF[n] == "Swimwear"]
for _ in range(5):   # C
    p, s, e, dl = delivered_recent(8, 22); mk("discounted_underwear_womens", pick(WU), disc=1, purchase=p, ship=s, est=e, deliv=dl, pay=pick([VISA, MC]))
for _ in range(4):   # D
    p, s, e, dl = delivered_recent(8, 22); mk("discounted_underwear_mens", pick(MU), disc=1, purchase=p, ship=s, est=e, deliv=dl, pay=pick([VISA, MC]))
for _ in range(5):   # E
    p, s, e, dl = delivered_recent(8, 22); mk("fragrance_return", pick(FR), disc=int(rng.random() < .3), purchase=p, ship=s, est=e, deliv=dl, pay=pick([VISA, MC]))
for _ in range(6):   # F: outside the 30-day window
    p, s, e, dl = delivered_recent(60, 120); mk("unsupported_refund_expired_window", sample_item(p), purchase=p, ship=s, est=e, deliv=dl, pay=pick([VISA, MC, COD]))
for _ in range(4):   # G: cancel-before-shipping candidates
    p = SNAP - dt.timedelta(days=int(rng.integers(0, 2))); mk("cancel_before_shipping", sample_item(p), purchase=p, ship=None, est=add_wd(p, int(rng.integers(4, 9))), deliv=None, status="processing", sc=0, pay=pick([VISA, MC, COD]))
for _ in range(3):   # H
    p = SNAP - dt.timedelta(days=int(rng.integers(3, 16))); mk("cancelled_order_refund_inquiry", sample_item(p), purchase=p, ship=None, est=add_wd(p, int(rng.integers(4, 9))), deliv=None, status="cancelled", sc=0, pay=pick([VISA, MC]))
for _ in range(4):   # I
    p, s, e, dl = delivered_recent(8, 22); mk("swimwear_return", pick(SW), purchase=p, ship=s, est=e, deliv=dl, pay=pick([VISA, MC]))
for _ in range(4):   # J
    p, s, e, dl = delivered_recent(8, 22); mk("cod_return_refund_method", sample_item(p), purchase=p, ship=s, est=e, deliv=dl, pay=COD, method=HOME)
for _ in range(4):   # K
    q = int(rng.integers(2, 4)); s0 = roll(SNAP - dt.timedelta(days=int(rng.integers(3, 6)))); p = s0 - dt.timedelta(days=int(rng.integers(1, 3)))
    mk("split_shipment_in_transit", sample_item(p), qty=q, purchase=p, ship=s0, est=add_wd(SNAP, int(rng.integers(2, 6))), deliv=None, status="shipped", sc=min(q, 3), pay=pick([VISA, MC]))
for _ in range(4):   # L
    ship = roll(SNAP - dt.timedelta(days=int(rng.integers(5, 8)))); p = ship - dt.timedelta(days=1)
    dl = add_wd(ship, 2); assert dl <= SNAP
    mk("delivered_not_received_candidate", sample_item(p), purchase=p, ship=ship, est=add_wd(dl, 1), deliv=dl, method=HOME, pay=pick([VISA, MC, COD]))
for _ in range(3):   # M1: free shipping (non-discounted > 3,999)
    p, s, e, dl = delivered_recent(10, 40); mk("free_shipping_threshold_nondiscounted", "Women's Wool Blend Coat", purchase=p, ship=s, est=e, deliv=dl, pay=pick([VISA, MC]))
for _ in range(3):   # M2: discounted but > 3,999 -> pays shipping
    p, s, e, dl = delivered_recent(10, 40); mk("free_shipping_threshold_discounted", "Women's Puffer Jacket", qty=2, disc=1, dpct=.2, purchase=p, ship=s, est=e, deliv=dl, pay=pick([VISA, MC]))
KIDS = [n for n in BASE_PRICE if n.startswith(("Kids'", "Girls'", "Boys'", "Baby")) and CAT_OF[n] == "Clothing"]
for _ in range(4):   # N: in-store return window
    p = SNAP - dt.timedelta(days=int(rng.integers(10, 26))); mk("in_store_return_window", pick(KIDS), channel="In-Store", purchase=p, pay=pick([VISA, MC, CASH]))

def main():
    n_base = N_TOTAL - len(EDGE)
    rows = [make_base_row() for _ in range(n_base)] + EDGE
    df = pd.DataFrame(rows)
    # customers: some customers have multiple orders (SYNTHETIC repeat model; Olist is ~97% one-time, too low for fashion retail)
    sizes, tot = [], 0
    while tot < N_TOTAL:
        s = int(rng.choice([1, 2, 3, 4, 5], p=[.80, .13, .045, .015, .01])); sizes.append(s); tot += s
    ids = rng.choice(9_000_000, len(sizes), replace=False) + 1_000_000
    cust = np.repeat([f"CUST-{i}" for i in ids], sizes)[:N_TOTAL]
    rng.shuffle(cust); df["customer_id"] = cust
    df = df.sort_values(["purchase_date", "scenario_tag"], kind="stable").reset_index(drop=True)
    df["order_id"] = [f"SYN-ORD-{i:06d}" for i in range(1, N_TOTAL + 1)]
    for c in ("purchase_date", "shipping_date", "estimated_delivery_date", "delivery_date"):
        df[c] = df[c].apply(lambda x: "" if x is None or (isinstance(x, float) and np.isnan(x)) else x.isoformat())
    cols = ["customer_id","order_id","purchase_date","purchase_channel","shipping_date","estimated_delivery_date",
            "delivery_date","order_status","delivery_method","payment_method","product_name","product_category",
            "quantity","is_discounted","item_total_egp","shipping_fee_egp","cod_fee_egp","order_total_egp",
            "shipment_count","scenario_tag"]
    df = df[cols]
    df.to_csv("data/customers/customers.csv", index=False)
    print(df.shape, df.scenario_tag.ne("standard").sum(), "edge rows")

if __name__ == "__main__":
    main()
