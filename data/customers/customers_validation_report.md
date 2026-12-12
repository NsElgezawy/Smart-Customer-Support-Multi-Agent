# customers.csv - Validation Report

**All records are SYNTHETIC** (not real ZARA transactions or people). Snapshot date: 2026-12-12.

## 0. Method notes and assumptions

- **Olist reference:** the Olist CSVs could not be downloaded in the build environment (no network / Kaggle login). Reference values come from aggregates published in public analyses of the Olist dataset (see section 2), not from inspecting the raw files. No Olist rows or IDs were copied. Faker was not available offline; it was not needed because the schema contains no names or contact data (IDs are random `CUST-`/`SYN-ORD-` codes).
- **From Olist (statistical shape):** late-delivery rate (~7%), late-size mix, quantity per order (~1.13), payment mix (card / boleto / voucher mapped to Visa+Mastercard / COD / Voucher Card), cancellation rate (~1.2% online), stale in-transit orders, day-of-week and November seasonality, right-skewed prices.
- **From collected ZARA Egypt policies:** delivery methods and fees (home 89 EGP, drop point 69 EGP, store pickup free, free over 3,999 EGP for non-discounted items only), COD fee 49 EGP, payment methods (Visa, Mastercard, Payment on Delivery, Voucher Card), 2-12 working-day promise, working-day-only deliveries.
- **Synthetic assumptions (not from Olist or ZARA):** online/in-store split (75/25); delivery-method split; discount rates and timing; all product names and prices (plausible, not real ZARA prices); in-store payment methods (incl. Cash); Sun-Thu working days; repeat-customer rate; one product per row, so `shipment_count` > 1 only occurs when `quantity` >= 2; `cod_fee_egp` is an added column so that `order_total_egp` stays checkable; whole-EGP amounts; for split orders `shipping_date` = first shipment and `delivery_date` = last delivery.
- **Interpretation:** 'free over 3,999 EGP only for non-discounted items' is applied as: free when the item is not discounted and its total exceeds 3,999 EGP.

## 1. Integrity checks

| # | Check | Result | Detail |
|---|---|---|---|
| 1 | Row count == 25,000 | PASS | 25,000 |
| 2 | Columns (20 expected) | PASS | customer_id, order_id, purchase_date, purchase_channel, shipping_date, estimated_delivery_date, delivery_date, order_status, delivery_method, payment_method, product_name, product_category, quantity, is_discounted, item_total_egp, shipping_fee_egp, cod_fee_egp, order_total_egp, shipment_count, scenario_tag |
| 3 | order_id unique | PASS | 25,000 unique |
| 4 | order_id / customer_id carry synthetic prefix | PASS |  |
| 5 | No missing values in always-required columns | PASS |  |
| 6 | Date format YYYY-MM-DD | PASS |  |
| 7 | Statuses valid | PASS | {'delivered': 18085, 'completed': 6322, 'shipped': 237, 'cancelled': 233, 'processing': 123} |
| 8 | In-store rows: completed, no shipping/est/delivery dates, 0 shipments | PASS |  |
| 9 | Online rows always have estimated_delivery_date | PASS |  |
| 10 | delivery_date present iff status == delivered | PASS |  |
| 11 | shipping_date present iff status in (shipped, delivered) | PASS |  |
| 12 | shipment_count: 0 if not shipped/delivered, else >=1 | PASS |  |
| 13 | shipment_count <= quantity and >1 only if quantity>=2 | PASS |  |
| 14 | purchase_date <= snapshot (2026-12-12) | PASS | range 2025-01-01 .. 2026-12-12 |
| 15 | purchase <= shipping | PASS |  |
| 16 | shipping <= delivery | PASS |  |
| 17 | delivery_date <= snapshot; shipping_date <= snapshot | PASS |  |
| 18 | estimated_delivery_date >= purchase_date + 2 days | PASS |  |
| 19 | shipping/delivery on working days (assumed Sun-Thu) | PASS |  |
| 20 | shipped rows: no delivery date, shipping_date <= snapshot | PASS |  |
| 21 | order_total = item_total + shipping_fee + cod_fee (all rows) | PASS |  |
| 22 | All money values >= 0 and item_total > 0 | PASS |  |
| 23 | Shipping fee rule (89 home / 69 drop / 0 store & in-store; free if non-discounted > 3,999) | PASS | free-shipping rows: 768 |
| 24 | COD fee = 49 only for Payment on Delivery | PASS |  |
| 25 | COD only with Home Delivery | PASS |  |
| 26 | Online payments in {Visa, Mastercard, COD, Voucher Card}; in-store in {Visa, Mastercard, Cash} | PASS |  |
| 27 | Delivery methods valid per channel | PASS |  |
| 28 | product_name -> category consistent with catalogue | PASS |  |
| 29 | item_total divisible by quantity; unit price within 0.3x-2.0x of catalogue base | PASS | unit/base range 0.34-1.61 |
| 30 | quantity in 1..4 | PASS |  |
| 31 | is_discounted in {0,1} | PASS |  |
| 32 | Edge-case tags present (>=14 tags, all with rows) | PASS | 15 tags / 65 rows |
| 33 | Edge cases satisfy the policy condition they were designed for | PASS |  |

**33 / 33 checks passed.**

## 2. Distributions (generated vs Olist reference)

| Metric | Generated | Olist reference (published analyses) |
|---|---|---|
| Online orders: delivered / shipped / cancelled / processing | delivered 96.8%, shipped 1.3%, cancelled 1.2%, processing 0.7% | delivered 97.0%, shipped 1.1%, canceled 0.6% (+0.6% unavailable) - Olist is a finished historical snapshot, so no 'processing' |
| Late % of delivered | 7.1% | 6.8% - 8.1% |
| Late-delivery size mix (1-3d / 4-7d / 8d+) | 26% / 33% / 41% | 29% / 27% / 44% |
| Avg purchase-to-delivery (calendar days) | 7.3 (mode 6) | 12.1 - 12.5 (mode 7); ZARA is domestic with a 2-12 working-day promise, so shorter is intended |
| Payment mix, online (Visa+Mastercard / COD / Voucher) | 75.8% / 18.7% / 5.6% | credit+debit card 75.4% / boleto 19.0% / voucher 5.6% (mapped as analogues) |
| Avg quantity per order | 1.13 | 1.13 items per order |
| Customers / customers with >1 order | 19,101 / 20.1% | Olist repeat ~3% (deliberately raised: fashion retail repeat purchase is higher; synthetic assumption) |

### Status (all rows)

| order_status   |    % |
|:---------------|-----:|
| delivered      | 72.3 |
| completed      | 25.3 |
| shipped        |  0.9 |
| cancelled      |  0.9 |
| processing     |  0.5 |

### Purchase channel

| purchase_channel   |    % |
|:-------------------|-----:|
| Online             | 74.7 |
| In-Store           | 25.3 |

### Delivery method

| delivery_method     |    % |
|:--------------------|-----:|
| Home Delivery       | 46.6 |
| In-Store Purchase   | 25.3 |
| Ship to Zara Store  | 18.9 |
| Drop Point Delivery |  9.3 |

### Payment method (all rows)

| payment_method            |    % |
|:--------------------------|-----:|
| Visa                      | 42.6 |
| Mastercard                | 34.2 |
| Payment on Delivery (COD) | 13.9 |
| Cash                      |  5.1 |
| Voucher Card              |  4.2 |

### Product category

| product_category   |    % |
|:-------------------|-----:|
| Clothing           | 51.9 |
| Footwear           | 11.6 |
| Accessories        |  9.1 |
| Underwear          |  8   |
| Bags               |  6.8 |
| Fragrances         |  6.3 |
| Swimwear           |  3.2 |
| Cosmetics          |  3   |

### Other
- Discounted share: 30.7%
- shipment_count: {0: 6678, 1: 17910, 2: 373, 3: 39}
- Total order value: 42,705,008 EGP; mean order 1,708 EGP; median 1,190 EGP

## 3. Missing values (empty cells)

| Column | Empty | Why |
|---|---|---|
| shipping_date | 6,678 | in-store, processing, cancelled |
| estimated_delivery_date | 6,322 | in-store only |
| delivery_date | 6,915 | not delivered (in-store, processing, shipped, cancelled) |
| all other columns | 0 | - |

## 4. Designed edge cases (`scenario_tag`)

| scenario_tag | Rows |
|---|---|
| unsupported_refund_expired_window | 6 |
| delivered_late_9plus_days | 6 |
| delayed_order_in_transit | 6 |
| fragrance_return | 5 |
| discounted_underwear_womens | 5 |
| swimwear_return | 4 |
| cod_return_refund_method | 4 |
| discounted_underwear_mens | 4 |
| in_store_return_window | 4 |
| delivered_not_received_candidate | 4 |
| split_shipment_in_transit | 4 |
| cancel_before_shipping | 4 |
| free_shipping_threshold_discounted | 3 |
| free_shipping_threshold_nondiscounted | 3 |
| cancelled_order_refund_inquiry | 3 |
| **Total** | **65** |
| standard (sampled) | 24,935 |
