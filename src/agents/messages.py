"""Bilingual (English / Arabic) message catalogue used by the Resolution Agent.

Every customer-facing sentence lives here so wording can be reviewed in one place.
IMPORTANT for the validator: every number inside these templates must come either
from the policy documents (and the sentence must cite that chunk) or from the
``{placeholders}`` that the Resolution Agent fills from the order data.  Do not add
numbers that appear in neither.
"""
from __future__ import annotations

# Group related lines without changing the order selected by the resolution agent.
SECTIONS = {
    "order_found": ("Order Details", "تفاصيل الطلب"),
    "exch": ("Exchange Eligibility", "أهلية الاستبدال"),
    "exch_conditions": ("Exchange Requirements", "شروط الاستبدال"),
    "exch_where": ("How to Exchange Your Item", "خطوات الاستبدال"),
    "ret": ("Return Eligibility", "أهلية الإرجاع"),
    "ret_conditions": ("Return Requirements", "شروط الإرجاع"),
    "ret_store": ("How to Return Your Item", "خطوات الإرجاع"),
    "ret_home": ("How to Return Your Item", "خطوات الإرجاع"),
    "cat": ("Special Conditions", "شروط خاصة"),
    "refund": ("Refund Details", "تفاصيل استرداد المبلغ"),
    "del": ("Delivery Update", "حالة التوصيل"),
    "dnr": ("Delivery Update", "حالة التوصيل"),
    "dmg": ("Damaged Items", "المنتجات التالفة"),
    "wm": ("Your Items", "تفاصيل المنتجات"),
    "cancel": ("Order Cancellation", "إلغاء الطلب"),
    "chg": ("Order Changes", "تعديل الطلب"),
    "fees": ("Shipping Fees", "رسوم الشحن"),
    "pay": ("Payment Details", "تفاصيل الدفع"),
    "gap": ("What We Can Confirm", "المعلومات المتاحة"),
    "follow_up": ("Next Steps", "الخطوات التالية"),
}


def section_title(key: str, lang: str) -> str:
    if key in {"need_order", "escalate", "contact", "dmg_no_promise", "del_overdue_contact"}:
        key = "follow_up"
    titles = SECTIONS.get(key) or SECTIONS.get(key.partition("_")[0])
    return titles[lang == "ar"] if titles else ""


# key: (English, Arabic)
MSG: dict[str, tuple[str, str]] = {
    # ------------------------------------------------------------- frame
    "greeting": ("Hello,\n\nThank you for contacting VELORA Customer Support.",
                 "أهلاً بحضرتك،\n\nشكراً لتواصلك مع خدمة عملاء فيلورا."),
    "exchange_greeting": ("Hello,\n\nThank you for contacting VELORA Customer Support. "
                          "We’re happy to help with your exchange request.",
                          "أهلاً بحضرتك،\n\nشكراً لتواصلك مع خدمة عملاء فيلورا. يسعدنا مساعدتك في طلب الاستبدال."),
    "closing": ("If you have any further questions, please let us know. We’re always happy to help.",
                "لو عندك أي أسئلة تانية، يسعدنا نساعدك في أي وقت."),
    "signature": ("Best regards,\nVELORA Customer Support", "مع أطيب التحيات،\nخدمة عملاء فيلورا"),
    "sorry": ("I'm sorry for the inconvenience.", "نعتذر جداً عن الإزعاج."),
    "pressure": ("I understand how important this is to you. I can only apply the official policy, "
                 "so I can't promise a specific outcome in advance.",
                 "أتفهم أهمية الموضوع بالنسبة لحضرتك. أنا بطبّق السياسة الرسمية فقط، "
                 "فمش هقدر أوعد بنتيجة معينة مسبقاً."),
    "legal": ("I understand this is serious for you. I'm passing your case to our support team so a person can review it.",
              "أتفهم إن الموضوع مهم لحضرتك. هحوّل حالتك لفريق الدعم عشان حد من الفريق يراجعها."),
    "contact": ("You can also reach customer service by chat every day from 08:00 to 20:00.",
                "وتقدر كمان تتواصل مع خدمة العملاء عن طريق الشات كل يوم من 08:00 إلى 20:00."),
    "escalate": ("I'm passing your case to our support team so a person can review it and follow up with you.",
                 "هحوّل حالتك لفريق الدعم عشان حد من الفريق يراجعها ويتابع معاك."),

    # ------------------------------------------------------ order lookup
    "order_found": ("• Order ID: {order_id}\n• Product: {product}\n• Order status: {status}",
                    "• رقم الطلب: {order_id}\n• المنتج: {product}\n• حالة الطلب: {status}"),
    "need_order": ("To check the details of your order (for example your exact deadline), please send me your "
                   "order number (format SYN-ORD-xxxxxx).",
                   "عشان أراجع تفاصيل طلب حضرتك (زي المهلة المتاحة بالظبط)، ابعتلي رقم الأوردر "
                   "(بيكون بالشكل SYN-ORD-xxxxxx)."),
    "order_not_found": ("I couldn't find an order with that number. Please double-check it and send it again.",
                        "ملقيتش طلب بالرقم ده. من فضلك راجع الرقم وابعته تاني."),
    "order_mismatch": ("I couldn't verify that order for this account, so I can't share its details. "
                       "Please double-check the order number.",
                       "مقدرتش أتأكد إن الطلب ده تابع للحساب ده، فمش هقدر أشارك تفاصيله. من فضلك راجع رقم الأوردر."),
    "order_ambiguous": ("Your account has more than one order. Please tell me which order number you mean.",
                        "فيه أكتر من طلب على الحساب. من فضلك قولي رقم الأوردر اللي تقصده."),

    # ------------------------------------------------------------ returns
    "ret_general": ("Online orders can be returned within 30 days from the shipping date, and in-store purchases "
                    "within 30 days from the purchase date.",
                    "الطلبات الأونلاين ينفع ترجيعها خلال 30 يوم من تاريخ الشحن، والمشتريات من المتجر خلال 30 يوم من تاريخ الشراء."),
    "ret_open_online": ("Your return period is 30 days from the shipping date ({anchor}), so your deadline is "
                        "{deadline} ({days_left} day(s) left).",
                        "مهلة الإرجاع 30 يوم من تاريخ الشحن ({anchor})، يعني آخر موعد هو {deadline} (فاضل {days_left} يوم)."),
    "ret_open_store": ("Your return period is 30 days from the purchase date ({anchor}), so your deadline is "
                       "{deadline} ({days_left} day(s) left).",
                       "مهلة الإرجاع 30 يوم من تاريخ الشراء ({anchor})، يعني آخر موعد هو {deadline} (فاضل {days_left} يوم)."),
    "ret_expired_online": ("The return period is 30 days from the shipping date ({anchor}), so the deadline was "
                           "{deadline} and it passed {days_ago} day(s) ago. Under the policy, this order is no longer "
                           "eligible for a return.",
                           "مهلة الإرجاع 30 يوم من تاريخ الشحن ({anchor})، يعني آخر موعد كان {deadline} وعدّى من {days_ago} يوم. "
                           "حسب السياسة، الطلب ده مبقاش مؤهل للإرجاع."),
    "ret_expired_store": ("The return period is 30 days from the purchase date ({anchor}), so the deadline was "
                          "{deadline} and it passed {days_ago} day(s) ago. Under the policy, this order is no longer "
                          "eligible for a return.",
                          "مهلة الإرجاع 30 يوم من تاريخ الشراء ({anchor})، يعني آخر موعد كان {deadline} وعدّى من {days_ago} يوم. "
                          "حسب السياسة، الطلب ده مبقاش مؤهل للإرجاع."),
    "ret_warranty_hint": ("If the item is faulty, the warranty process is separate: please contact customer service or "
                          "visit a VELORA store.",
                          "لو المنتج فيه عيب، الضمان ليه إجراء منفصل: من فضلك تواصل مع خدمة العملاء أو زور أي فرع فيلورا."),
    "ret_not_started": ("Your order hasn't shipped yet (status: {status}), so the return period hasn't started. "
                        "It is counted from the shipping date, and your exact deadline will appear in your order details.",
                        "طلبك لسه ما اتشحنش (الحالة: {status})، فمهلة الإرجاع لسه ما بدأتش. بتتحسب من تاريخ الشحن، "
                        "وآخر موعد بالظبط هيظهر في تفاصيل الطلب."),
    "ret_in_transit": ("Your order is on its way. Once you receive it you can return it; the deadline is {deadline} "
                       "(30 days from the shipping date, {anchor}).",
                       "طلبك في الطريق. أول ما يوصلك تقدر ترجّعه؛ آخر موعد هو {deadline} (30 يوم من تاريخ الشحن، {anchor})."),
    "ret_cancelled": ("This order was cancelled, so there is nothing to return. The documents I have don't explain "
                      "refunds for cancelled orders, so I'm passing this to our support team to check.",
                      "الطلب ده ملغي، فمفيش حاجة تترجّع. الوثائق اللي معايا مش بتشرح الاسترداد للطلبات الملغية، "
                      "فهحوّل الموضوع لفريق الدعم عشان يراجعوه."),
    "ret_conditions": ("Items must be in their original condition with all labels, and the return must be made in the "
                       "same market/region where you bought them.",
                       "لازم المنتجات تكون في حالتها الأصلية وعليها كل الليبلز، والإرجاع لازم يتم في نفس السوق/المنطقة اللي اشتريت منها."),
    "ret_store": ("You can return items for free at any VELORA store (for online and in-store purchases); just bring the "
                  "items and your purchase receipt.",
                  "تقدر ترجّع المنتجات مجاناً في أي فرع فيلورا (للمشتريات الأونلاين والمتجر)؛ بس هات المنتجات وإيصال الشراء."),
    "ret_home": ("For online purchases you can also request a home collection. It costs 60 EGP, deducted from your "
                 "refund, and a carrier collects the package within 24-48 hours.",
                 "للمشتريات الأونلاين تقدر كمان تطلب استلام من البيت. تكلفته 60 جنيه بتتخصم من المبلغ المسترد، "
                 "وشركة الشحن بتستلم الطرد خلال 24-48 ساعة."),
    "refund_online": ("Refund: you can choose to be refunded to the same payment method or to a Voucher Card "
                      "(if you requested an online return).",
                      "الاسترداد: تقدر تختار ترجّع الفلوس على نفس وسيلة الدفع أو على Voucher Card (لو طلبت الإرجاع أونلاين)."),
    "refund_cod": ("Because this order was paid cash on delivery, the refund is made on a Voucher Card or by bank "
                   "transfer. If you prefer cash, you can request the return directly in a VELORA store.",
                   "بما إن الطلب ده اتدفع كاش عند الاستلام، الاسترداد بيتم على Voucher Card أو تحويل بنكي. "
                   "ولو تفضّل كاش، تقدر تطلب الإرجاع مباشرة من أي فرع فيلورا."),
    "refund_store": ("Because this was an in-store purchase, the refund goes to the same payment method used for the "
                     "purchase; if that isn't possible, store staff will advise an alternative.",
                     "بما إن ده كان شراء من المتجر، الاسترداد بيرجع على نفس وسيلة الدفع المستخدمة؛ "
                     "ولو ده مش ممكن، موظفين الفرع هيقترحوا بديل."),
    "refund_general": ("For online purchases, refunds go back to the payment method used, or you can choose a "
                       "Voucher Card if you requested an online return. Cash-on-delivery refunds use a Voucher Card "
                       "or bank transfer. For in-store purchases, the original payment method applies where possible.",
                       "للمشتريات الأونلاين الاسترداد بيرجع على وسيلة الدفع المستخدمة، ولو طلبت الإرجاع أونلاين تقدر "
                       "تختار Voucher Card. للدفع عند الاستلام الاسترداد على Voucher Card أو بتحويل بنكي. "
                       "ومشتريات المتجر بترجع على وسيلة الدفع الأصلية لو أمكن."),
    "refund_timing": ("If you send the return with a carrier, it is processed within 72 hours after it reaches our "
                      "facilities, and the amount reaches you within a maximum of 14 days depending on your bank.",
                      "لو بعت الإرجاع عن طريق شركة شحن، بيتم معالجته خلال 72 ساعة من وصوله لمخازننا، "
                      "والمبلغ بيوصلك في خلال 14 يوم كحد أقصى حسب البنك."),
    "refund_late": ("If more than 14 days have passed since your return and you haven't received the refund, use the "
                    "return confirmation email to ask your bank to speed up the process.",
                    "لو عدّى أكتر من 14 يوم على الإرجاع ولسه الفلوس ما وصلتش، استخدم إيميل تأكيد الإرجاع واطلب من البنك يسرّع الإجراء."),
    "refund_confirm": ("After a return is completed you receive a confirmation email, and the refund invoice is available "
                       "in your order details.",
                       "بعد إتمام الإرجاع بيوصلك إيميل تأكيد، وفاتورة الاسترداد بتلاقيها في تفاصيل الطلب."),
    "refund_no_record": ("I don't have return or refund records in the data available to me, so I can't check the "
                         "status of a specific refund.",
                         "مفيش عندي سجلات للإرجاع أو الاسترداد في البيانات المتاحة، فمقدرش أتحقق من حالة استرداد معيّن."),

    "ret_age_hint": ("From what you describe (about {age_days} days ago), this purchase may be beyond the 30-day return "
                     "period. I can't confirm eligibility or guarantee a refund; a support agent will review it.",
                     "من اللي حضرتك وصفته (من حوالي {age_days} يوم)، ممكن الشراء ده يكون عدّى مهلة الإرجاع (30 يوم). "
                     "مقدرش أأكد الأهلية أو أضمن استرداد؛ موظف الدعم هيراجع الحالة."),
    "human_review": ("Any refund, return or cancellation is decided by a support agent after reviewing your case.",
                     "أي استرداد أو إرجاع أو إلغاء بيتقرر من موظف الدعم بعد مراجعة حالتك."),

    # ------------------------------------------------ special categories
    "cat_mens_underwear": ("Men's underwear cannot be returned or exchanged under the special return conditions, "
                           "so this item is not eligible.",
                           "الملابس الداخلية الرجالي مينفعش ترجيعها أو استبدالها حسب شروط الإرجاع الخاصة، فالمنتج ده غير مؤهل."),
    "cat_kids_underwear": ("Kids' underwear cannot be returned or exchanged, except socks, tights, tops, bodysuits and "
                           "vests kept in their original packaging, so this item is not eligible.",
                           "الملابس الداخلية الأطفال مينفعش ترجيعها أو استبدالها، ما عدا الشرابات والكولون والتوبات والبادي والفانلات "
                           "في عبوتها الأصلية، فالمنتج ده غير مؤهل."),
    "cat_kids_underwear_ok": ("This kids' item can only be returned or exchanged in its original packaging.",
                              "المنتج ده (أطفال) ينفع ترجيعه أو استبداله بس لو في عبوته الأصلية."),
    "cat_womens_underwear": ("Women's underwear can be returned or exchanged only if it is in the same condition as "
                             "purchased and still has its bag or protective sticker.",
                             "الملابس الداخلية الحريمي ينفع ترجيعها أو استبدالها بس لو في نفس حالتها وقت الشراء وعليها الكيس أو الاستيكر الواقي."),
    "cat_swimwear": ("Swimwear must still have its hygiene sticker.", "ملابس السباحة لازم يكون عليها استيكر النظافة."),
    "cat_fragrance": ("Fragrances must be returned in the original sealed packaging.",
                      "العطور لازم تترجّع في عبوتها الأصلية المقفولة."),
    "cat_cosmetics": ("Cosmetics must be returned in the original sealed packaging and in original condition.",
                      "مستحضرات التجميل لازم تترجّع في عبوتها الأصلية المقفولة وفي حالتها الأصلية."),
    "cat_accessories": ("Accessories must be returned with the bag or original cardboard packaging intact.",
                        "الإكسسوارات لازم تترجّع مع الكيس أو العلبة الكرتون الأصلية سليمة."),

    # ----------------------------------------------------------- exchange
    "exch_general": ("Exchanges are free. Online orders can be exchanged within 30 days from the shipping date, and "
                     "in-store purchases within 30 days from the purchase date.",
                     "الاستبدال مجاني. الطلبات الأونلاين ينفع استبدالها خلال 30 يوم من تاريخ الشحن، والمشتريات من المتجر خلال 30 يوم من تاريخ الشراء."),
    "exch_open_online": ("Your item is eligible for a free exchange if it meets the requirements below.\n"
                         "• Exchange period: 30 days from the shipping date\n• Shipping date: {anchor}\n"
                         "• Exchange deadline: {deadline}\n• Exchange fee: Free",
                         "تقدر تستبدل المنتج مجاناً لو استوفى الشروط الموضحة أدناه.\n"
                         "• مهلة الاستبدال: 30 يوم من تاريخ الشحن\n• تاريخ الشحن: {anchor}\n"
                         "• آخر موعد للاستبدال: {deadline}\n• رسوم الاستبدال: مجاناً"),
    "exch_open_store": ("Your item is eligible for a free exchange if it meets the requirements below.\n"
                        "• Exchange period: 30 days from the purchase date\n• Purchase date: {anchor}\n"
                        "• Exchange deadline: {deadline}\n• Exchange fee: Free",
                        "تقدر تستبدل المنتج مجاناً لو استوفى الشروط الموضحة أدناه.\n"
                        "• مهلة الاستبدال: 30 يوم من تاريخ الشراء\n• تاريخ الشراء: {anchor}\n"
                        "• آخر موعد للاستبدال: {deadline}\n• رسوم الاستبدال: مجاناً"),
    "exch_expired": ("The exchange period ended on {deadline} ({days_ago} day(s) ago), so this order is no longer "
                     "eligible for an exchange under the policy.",
                     "مهلة الاستبدال خلصت في {deadline} (من {days_ago} يوم)، فالطلب ده مبقاش مؤهل للاستبدال حسب السياسة."),
    "exch_conditions": ("• Keep the item in its original condition with all labels attached.\n"
                        "• Exchange it in the same market or region where you purchased it.",
                        "• لازم المنتج يكون في حالته الأصلية وعليه كل الملصقات.\n"
                        "• الاستبدال لازم يتم في نفس السوق أو المنطقة اللي اشتريت منها."),
    "exch_where": ("Visit any VELORA store with your item and your purchase receipt or VELORA QR code. "
                   "You can choose a different size or color. For online orders, you don’t need to submit a return request first.",
                   "تقدر تستبدل بمقاس أو لون تاني في أي فرع فيلورا؛ هات إيصال الشراء أو كود QR بتاع فيلورا. "
                   "وللطلبات الأونلاين مش لازم تعمل طلب إرجاع قبلها."),
    "exch_not_started": ("Your order hasn't been delivered yet (status: {status}). Once you receive it you can exchange it "
                         "for free within 30 days from the shipping date.",
                         "طلبك لسه ما وصلش (الحالة: {status}). أول ما يوصلك تقدر تستبدله مجاناً خلال 30 يوم من تاريخ الشحن."),

    # ------------------------------------------------------------ delivery
    "del_overdue": ("Your order was estimated to arrive on {est}, which was {days} day(s) ago, and it has not been "
                    "delivered yet (status: {status}).",
                    "كان متوقع يوصل طلبك في {est}، يعني من {days} يوم، ولسه ما اتسلمش (الحالة: {status})."),
    "del_overdue_policy": ("If we can't deliver on the estimated date we send an email, and the new delivery date appears "
                           "in your order details. You can also track your order in the Purchases section of your account.",
                           "لو مقدرناش نسلّم في الموعد المتوقع بنبعتلك إيميل، والموعد الجديد بيظهر في تفاصيل الطلب. "
                           "وتقدر كمان تتابع طلبك من قسم Purchases في حسابك."),
    "del_overdue_contact": ("If you don't see an update, please contact customer service so we can review your case.",
                            "ولو مفيش تحديث ظاهر، من فضلك تواصل مع خدمة العملاء عشان نراجع حالتك."),
    "del_on_time": ("Your order is still within its estimated delivery date ({est}). Its status is: {status}. You can track "
                    "it in the Purchases section of your account.",
                    "طلبك لسه في الميعاد المتوقع للتسليم ({est}). حالته: {status}. تقدر تتابعه من قسم Purchases في حسابك."),
    "del_late_done": ("Our records show your order was delivered on {delivered}, {days} day(s) after the estimated date "
                      "({est}). I'm sorry about the delay.",
                      "سجلاتنا بتقول إن طلبك اتسلّم في {delivered}، يعني بعد الموعد المتوقع ({est}) بـ {days} يوم. نعتذر عن التأخير."),
    "del_done": ("Our records show your order was delivered on {delivered} (estimated date: {est}).",
                 "سجلاتنا بتقول إن طلبك اتسلّم في {delivered} (الموعد المتوقع: {est})."),
    "del_not_shipped": ("Your order is being processed and hasn't shipped yet. Its estimated delivery date is {est}.",
                        "طلبك قيد التجهيز ولسه ما اتشحنش. الموعد المتوقع للتسليم هو {est}."),
    "del_split": ("Your order was split into {n} shipments, so items can arrive separately. Check each delivery in your "
                  "order details.",
                  "طلبك اتقسّم على {n} شحنات، فممكن القطع توصل منفصلة. راجع كل شحنة في تفاصيل الطلب."),
    "del_instore": ("This was an in-store purchase, so there is no delivery.",
                    "ده كان شراء من المتجر، فمفيش توصيل."),
    "del_cancelled": ("This order was cancelled, so it will not be delivered.", "الطلب ده ملغي، فمش هيتسلّم."),
    "del_general": ("If we can't deliver on the estimated date we send an email, and the new delivery date appears in your "
                    "order details. You can track your order in the Purchases section of your account.",
                    "لو مقدرناش نسلّم في الموعد المتوقع بنبعتلك إيميل، والموعد الجديد بيظهر في تفاصيل الطلب. "
                    "وتقدر تتابع طلبك من قسم Purchases في حسابك."),
    "dnr_record": ("Our records show your order as delivered on {delivered}.",
                   "سجلاتنا بتقول إن طلبك اتسلّم في {delivered}."),
    "dnr_action": ("Since you haven't received it, please contact customer service and we will check with the carrier.",
                   "بما إنك ما استلمتوش، من فضلك تواصل مع خدمة العملاء وهنراجع الموضوع مع شركة الشحن."),
    "dnr_not_delivered": ("Our records do not show your order as delivered yet (status: {status}).",
                          "سجلاتنا مش بتوضح إن طلبك اتسلّم لسه (الحالة: {status})."),

    # ------------------------------------------------- damaged / wrong item
    "dmg_policy": ("Faulty or damaged items are handled through customer service or in a VELORA store. "
                   "If the item was bought in a physical store, visit a store so the staff can assess it.",
                   "المنتجات التالفة أو المعيبة بتتعامل معاها خدمة العملاء أو أي فرع فيلورا. "
                   "ولو اشتريت المنتج من فرع، زور الفرع عشان الموظفين يقيّموه."),
    "dmg_window_open": ("You can also use the standard return option: your deadline is {deadline} ({days_left} day(s) left).",
                        "وتقدر كمان تستخدم الإرجاع العادي: آخر موعد هو {deadline} (فاضل {days_left} يوم)."),
    "dmg_window_expired": ("The standard return deadline ({deadline}) has passed, but the faulty-item process above still "
                           "applies.",
                           "موعد الإرجاع العادي ({deadline}) عدّى، لكن إجراء المنتجات المعيبة اللي فوق لسه ينطبق."),
    "dmg_no_promise": ("I can't confirm a refund or replacement myself; the outcome is decided after our team reviews the case.",
                       "مقدرش أأكد استرداد أو استبدال بنفسي؛ النتيجة بتتحدد بعد ما فريقنا يراجع الحالة."),
    "wm_policy": ("If you received an item that doesn't match what you purchased, we check what happened and provide a "
                  "solution.",
                  "لو استلمت منتج مش مطابق للي اشتريته، بنراجع اللي حصل ونوفر حل."),
    "wm_split": ("Your order may have been split into several deliveries, so please also check the order details in your "
                 "account for the remaining items.",
                 "ممكن يكون طلبك اتقسّم على أكتر من شحنة، فراجع تفاصيل الطلب في حسابك عشان تتأكد من باقي القطع."),

    # ------------------------------------------------------ cancel / change
    "cancel_processing": ("Your order is still being processed. An order can be cancelled as long as its status allows it; "
                          "if available, you'll see the option in the order details of your account (guest orders: use "
                          "the link in the confirmation email).",
                          "طلبك لسه قيد التجهيز. ينفع تلغي الطلب طالما حالته بتسمح؛ لو متاح هتلاقي الخيار في تفاصيل الطلب في حسابك "
                          "(لطلبات الضيف: استخدم اللينك في إيميل التأكيد)."),
    "cancel_shipped": ("Your order has already shipped (status: {status}), so I can't confirm that cancelling is still possible; "
                       "please check the cancel option in your order details.",
                       "طلبك اتشحن بالفعل (الحالة: {status})، فمقدرش أأكد إن الإلغاء لسه متاح؛ من فضلك شوف خيار الإلغاء في تفاصيل الطلب."),
    "cancel_delivered": ("Cancellation depends on the order status, and your order has already been delivered, so the "
                         "option to use is a return.",
                         "الإلغاء بيعتمد على حالة الطلب، وطلبك اتسلّم بالفعل، فالخيار المناسب هو الإرجاع."),
    "cancel_done": ("This order is already cancelled.", "الطلب ده ملغي بالفعل."),
    "cancel_general": ("An order can be cancelled as long as its status allows it. If available, you'll see the option in "
                       "the order details of your account (guest orders: use the link in the confirmation email).",
                       "ينفع تلغي الطلب طالما حالته بتسمح. لو متاح هتلاقي الخيار في تفاصيل الطلب في حسابك (لطلبات الضيف: استخدم اللينك في إيميل التأكيد)."),
    "chg_address": ("Registered users who chose home delivery can change the delivery address from the order details in "
                    "their account, as long as the order status allows it.",
                    "المستخدم المسجّل اللي اختار التوصيل للمنزل يقدر يغيّر عنوان التوصيل من تفاصيل الطلب في حسابه، طالما حالة الطلب بتسمح."),
    "chg_not_home": ("This order uses {method}, and address changes apply to home delivery.",
                     "الطلب ده طريقة توصيله {method}، وتغيير العنوان متاح للتوصيل للمنزل."),
    "chg_status": ("Your order status is {status}; please check in the order details whether the option is still available.",
                   "حالة طلبك {status}؛ من فضلك شوف في تفاصيل الطلب لو الخيار لسه متاح."),
    "chg_items": ("Once a purchase is completed, items can't be deleted or changed; after you receive the order you can "
                  "exchange or return.",
                  "بعد إتمام الشراء، مينفعش حذف أو تغيير المنتجات؛ وبعد ما تستلم الطلب تقدر تستبدل أو ترجّع."),
    "chg_method": ("The selected shipping method can't be changed once the purchase is completed.",
                   "طريقة الشحن المختارة مينفعش تتغيّر بعد إتمام الشراء."),

    # ------------------------------------------------------ fees / payment
    "fees": ("Home delivery takes 2-12 working days and costs 89 EGP; drop point delivery costs 69 EGP; shipping to a "
             "VELORA store is free. Shipping is free for orders over 3,999 EGP, only for non-discounted items.",
             "التوصيل للمنزل بياخد من 2 إلى 12 يوم عمل وتكلفته 89 جنيه؛ التوصيل لنقطة استلام (Drop Point) تكلفته 69 جنيه؛ "
             "والشحن لفرع فيلورا مجاني. والشحن مجاني للطلبات اللي فوق 3,999 جنيه، للمنتجات غير المخفضة بس."),
    "fees_order": ("For your order, the shipping fee charged was {fee} EGP ({method}).",
                   "في طلبك، رسوم الشحن المحسوبة كانت {fee} جنيه ({method})."),
    "fees_order_cod": ("Your order also includes a payment-on-delivery fee of {cod} EGP.",
                       "طلبك فيه كمان رسوم الدفع عند الاستلام: {cod} جنيه."),
    "pay_cod": ("Payment on Delivery adds a cost of 49 EGP to the order total at the time of purchase.",
                "الدفع عند الاستلام بيضيف 49 جنيه على إجمالي الطلب وقت الشراء."),
    "pay_charge": ("Card payments are charged as soon as the order is sent; with Payment on Delivery you pay on delivery.",
                   "الدفع بالكارت بيتخصم أول ما الطلب يتشحن؛ والدفع عند الاستلام بتدفعه وقت التسليم."),

    # ------------------------------------------------------- gaps / general
    "gap_store_address": ("I can't find the address of a store or office in the documents I have. You can use the store "
                          "finder on our website to find your nearest store.",
                          "مش لاقي عنوان فرع أو مكتب في الوثائق اللي معايا. تقدر تستخدم Store Finder على موقعنا عشان تلاقي أقرب فرع."),
    "gap_sale_item_rules": ("Note: the policy documents I have don't say whether discounted (sale) items follow different "
                            "return or refund rules, so I can only share the general rules above. Customer service can "
                            "confirm this for you.",
                            "ملحوظة: وثائق السياسة اللي معايا مش بتقول لو المنتجات المخفضة (السيل) ليها قواعد مختلفة في الإرجاع أو الاسترداد، "
                            "فأنا بشارك القواعد العامة اللي فوق بس. وخدمة العملاء تقدر تأكدلك ده."),
    "gap_compensation": ("The documents I have don't include any compensation or coupon policy, so I can't offer or promise "
                         "any. I'll pass your request to our support team.",
                         "الوثائق اللي معايا مفيهاش سياسة تعويضات أو كوبونات، فمقدرش أعرض أو أوعد بأي حاجة منها. هحوّل طلبك لفريق الدعم."),
    "gen_intro": ("This is what the official Help Center says on this topic:",
                  "ده اللي بيقوله مركز المساعدة الرسمي في الموضوع ده (النص الرسمي بالإنجليزي):"),
    "gen_item": ("{section}: {excerpt}", "{section}: {excerpt}"),
    "gen_partial": ("This may not fully answer your question.", "ممكن الإجابة دي متغطيش سؤالك بالكامل."),
    "no_evidence": ("I couldn't find an answer to this in the official policy documents.",
                    "مقدرتش ألاقي إجابة للموضوع ده في وثائق السياسة الرسمية."),
}

STATUS_LABEL: dict[str, tuple[str, str]] = {
    "delivered": ("delivered", "تم التسليم"),
    "shipped": ("shipped", "تم الشحن"),
    "processing": ("being processed", "قيد التجهيز"),
    "cancelled": ("cancelled", "ملغي"),
    "completed": ("completed (in-store purchase)", "مكتمل (شراء من المتجر)"),
}

DELIVERY_METHOD_LABEL: dict[str, tuple[str, str]] = {
    "Home Delivery": ("home delivery", "توصيل للمنزل"),
    "Drop Point Delivery": ("drop point delivery", "توصيل لنقطة استلام"),
    "Ship to Zara Store": ("shipping to a VELORA store", "شحن لفرع فيلورا"),
    "In-Store Purchase": ("in-store purchase", "شراء من المتجر"),
}
