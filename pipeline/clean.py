"""Təmizləmə qaydaları. Burada verilənlər bazası ilə heç bir əlaqə yoxdur:
funksiyalar sətirləri qəbul edib təmiz sətirlər və statistika qaytarır.
Beləliklə hər qaydanı ayrıca test etmək asandır."""
import csv
import unicodedata
from collections import Counter
from datetime import datetime

UNKNOWN_CUSTOMER_ID = "UNKNOWN"
ALLOWED_STATUSES = {"completed", "cancelled", "refunded"}

# --------------------------------------------------------------------------
# Köməkçi funksiyalar
# --------------------------------------------------------------------------
_AZ_TO_ASCII = str.maketrans(
    {"ə": "e", "ı": "i", "ö": "o", "ü": "u", "ş": "s", "ç": "c", "ğ": "g"}
)


def fold(text: str) -> str:
    """Açar kimi müqayisə üçün: kiçik hərf, boşluqsuz, Azərbaycan hərfləri ASCII-yə.
    'BƏDİİ' -> 'bedii', 'Uşaq kitabları' -> 'usaq kitablari'."""
    text = unicodedata.normalize("NFKD", text.strip().casefold())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.translate(_AZ_TO_ASCII)


def read_csv(path):
    # utf-8-sig: faylın əvvəlində BOM olsa da sütun adları pozulmasın
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _parse(value, formats, what):
    for fmt in formats:
        try:
            return datetime.strptime(value.strip(), fmt)
        except ValueError:
            pass
    raise ValueError(f"Tanınmayan {what} formatı: {value!r}")


def parse_date(value):
    # Gün-ay-il qəbul edilir: nöqtəli/slashlı tarixlərdə birinci rəqəm 12-dən böyük
    # ola bilir (31.12.2024), ikinci isə heç vaxt (ay mövqeyi). Yəni ay ikincidir.
    return _parse(value, ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"), "tarix").date().isoformat()


def parse_ts(value):
    return _parse(
        value,
        ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d.%m.%Y %H:%M"),
        "vaxt",
    ).strftime("%Y-%m-%d %H:%M:%S")


def parse_price(value):
    """'22 AZN', '25,00', '12.5 AZN', '' -> float | None"""
    value = value.replace("AZN", "").strip().replace(",", ".")
    return float(value) if value else None


# --------------------------------------------------------------------------
# Müştərilər
# --------------------------------------------------------------------------
CITY_MAP = {
    "baki": "Bakı", "baku": "Bakı",
    "sumqayit": "Sumqayıt", "sumgait": "Sumqayıt",
    "gence": "Gəncə", "ganja": "Gəncə",
    "seki": "Şəki", "sheki": "Şəki",
    "lenkeran": "Lənkəran",
}


def clean_customers(rows):
    stats = Counter()
    by_id = {}
    for r in rows:
        stats["input_rows"] += 1
        key = fold(r["city"])
        if key not in CITY_MAP:
            raise ValueError(f"Naməlum şəhər: {r['city']!r} ({r['customer_id']})")
        if r["city"] != CITY_MAP[key]:
            stats["city_normalized"] += 1
        if "/" in r["signup_date"] or "." in r["signup_date"]:
            stats["date_reformatted"] += 1
        email = r["email"].strip().lower()
        if not email:
            stats["email_missing_to_null"] += 1
        row = {
            "customer_id": r["customer_id"].strip(),
            "full_name": " ".join(r["full_name"].split()),
            "city": CITY_MAP[key],
            "signup_date": parse_date(r["signup_date"]),
            "email": email or None,
        }
        cid = row["customer_id"]
        if cid in by_id:
            stats["duplicate_id_rows"] += 1
            old = by_id[cid]
            # Dublikatlar yalnız ad registrində fərqlənir (ELNUR / Elnur):
            # tam BÖYÜK hərfli olmayan variant saxlanılır.
            if {k: v for k, v in old.items() if k != "full_name"} != \
               {k: v for k, v in row.items() if k != "full_name"}:
                stats["duplicate_id_CONFLICT"] += 1
            if old["full_name"].isupper() and not row["full_name"].isupper():
                by_id[cid] = row
        else:
            by_id[cid] = row
    stats["output_rows"] = len(by_id)
    return list(by_id.values()), stats


# --------------------------------------------------------------------------
# Məhsullar
# --------------------------------------------------------------------------
CATEGORY_MAP = {
    "biznes": "Biznes",
    "tarix": "Tarix",
    "usaq kitablari": "Uşaq kitabları",
    "texnologiya": "Texnologiya",
    "it": "IT",  # fərziyyə: IT = Texnologiya ola bilər (README-də qeyd olunub)
    "bedii": "Bədii ədəbiyyat",
    "bedii edebiyyat": "Bədii ədəbiyyat",
}


def clean_products(rows):
    stats = Counter()
    out = {}
    for r in rows:
        stats["input_rows"] += 1
        key = fold(r["category"])
        if key not in CATEGORY_MAP:
            raise ValueError(f"Naməlum kateqoriya: {r['category']!r} ({r['product_id']})")
        category = CATEGORY_MAP[key]
        if r["category"] != category:
            stats["category_normalized"] += 1
        price = parse_price(r["price"])
        if price is None:
            stats["price_missing"] += 1
        elif not r["price"].replace(".", "", 1).isdigit():
            stats["price_reformatted"] += 1
        out[r["product_id"].strip()] = {
            "product_id": r["product_id"].strip(),
            "title": r["title"].strip(),
            "category": category,
            "price": price,
        }
    stats["output_rows"] = len(out)
    return list(out.values()), stats


# --------------------------------------------------------------------------
# Sifarişlər
# --------------------------------------------------------------------------
def clean_orders(rows, known_products, known_customers):
    """Qaytarır: (yaxşı sətirlər, rədd edilənlər, statistika).

    Rədd edilənlər fakt cədvəlinə düşmür, rejected_orders cədvəlinə yazılır."""
    stats = Counter()
    unique = {}  # order_id -> (normallaşmış sətir, xam sətir)
    for raw in rows:
        stats["input_rows"] += 1
        order = {
            "order_id": raw["order_id"].strip(),
            "order_ts": parse_ts(raw["order_ts"]),
            "customer_id": raw["customer_id"].strip() or None,
            "product_id": raw["product_id"].strip(),
            "quantity": int(raw["quantity"]),
            "unit_price": parse_price(raw["unit_price"]),
            "status": raw["status"].strip().lower(),
        }
        if raw["status"] != order["status"]:
            stats["status_case_normalized"] += 1
        oid = order["order_id"]
        if oid in unique:
            if unique[oid][0] == order:
                stats["exact_duplicate_dropped"] += 1
            else:
                stats["conflicting_duplicate_last_wins"] += 1
                unique[oid] = (order, raw)
        else:
            unique[oid] = (order, raw)

    good, rejected = [], []
    for order, raw in unique.values():
        reason = None
        if order["status"] not in ALLOWED_STATUSES:
            reason = "bad_status"
        elif order["quantity"] <= 0:
            reason = "non_positive_quantity"
        elif order["unit_price"] is None or order["unit_price"] <= 0:
            reason = "bad_unit_price"
        elif order["product_id"] not in known_products:
            reason = "unknown_product"
        elif order["customer_id"] and order["customer_id"] not in known_customers:
            reason = "unknown_customer"

        if reason:
            stats[f"rejected_{reason}"] += 1
            rejected.append({"reason": reason, "raw": raw})
            continue
        if order["customer_id"] is None:
            stats["missing_customer_kept_as_UNKNOWN"] += 1
            order["customer_id"] = UNKNOWN_CUSTOMER_ID
        order["line_amount"] = round(order["quantity"] * order["unit_price"], 2)
        good.append(order)
    stats["output_rows"] = len(good)
    return good, rejected, stats
