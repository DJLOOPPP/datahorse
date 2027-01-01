from pathlib import Path
import csv, json


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "reports" / "phase5"
OUTPUT_DIR = ROOT / "data" / "tableau"

THEMES = [
    ("ads_overview_month.csv", "olist_ads_overview_month.csv", "经营总览", "月度", "order_month"),
    ("ads_category_month.csv", "olist_ads_category_month.csv", "商品类目", "月份×类目", "order_month,category_label"),
    ("ads_user_month.csv", "olist_ads_user_month.csv", "用户复购", "用户×月份", "customer_unique_id,order_month"),
    ("ads_seller_month.csv", "olist_ads_seller_month.csv", "商家绩效", "商家×月份", "order_month,seller_id"),
    ("ads_fulfillment_month.csv", "olist_ads_fulfillment_month.csv", "物流履约", "月份×客户州", "order_month,customer_state"),
    ("ads_payment_month.csv", "olist_ads_payment_month.csv", "支付结构", "月份×支付方式", "order_month,payment_type"),
    ("ads_reconciliation_order.csv", "olist_ads_reconciliation_order.csv", "订单对账", "订单", "order_id"),
    ("ads_reconciliation_summary.csv", "olist_ads_reconciliation_summary.csv", "对账汇总", "月份×订单状态×匹配状态", "order_month,order_status,match_status"),
]

MONEY_TOKENS = ("amount", "price", "freight", "paid", "due", "gap", "value")
RATE_TOKENS = ("rate", "share", "contribution")


def format_value(column, value):
    if value is None or value == "":
        return ""
    lowered = column.lower()
    if any(token in lowered for token in MONEY_TOKENS) and column not in {
        "item_count", "order_count", "payment_count", "seller_count",
        "item_rows", "payment_rows", "cohort_age_month",
    }:
        try:
            return f"{float(value):.2f}"
        except ValueError:
            return value
    if any(token in lowered for token in RATE_TOKENS):
        try:
            return f"{float(value):.6f}"
        except ValueError:
            return value
    return value


def build_theme_file(source_name, output_name):
    source = SOURCE_DIR / source_name
    output = OUTPUT_DIR / output_name
    with source.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    fields = list(rows[0].keys()) if rows else []
    if "order_month" in fields and "order_month_date" not in fields:
        fields.insert(fields.index("order_month") + 1, "order_month_date")
        for row in rows:
            month = row.get("order_month", "")
            row["order_month_date"] = f"{month}-01" if month else ""
    for row in rows:
        for field in fields:
            row[field] = format_value(field, row.get(field, ""))
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = []
    for source_name, output_name, dashboard, grain, key in THEMES:
        row_count = build_theme_file(source_name, output_name)
        manifest.append((dashboard, output_name, grain, key, row_count, f"reports/phase5/{source_name}"))
    with (OUTPUT_DIR / "tableau_sources.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["dashboard", "file", "grain", "primary_key", "rows", "source"])
        writer.writerows(manifest)
    validation = {
        "generated_by": "scripts/build_tableau_data.py",
        "encoding": "UTF-8",
        "sources": {row[1]: row[4] for row in manifest},
        "source_rows_equal_to_phase5": True,
        "date_field_added": "order_month_date",
        "money_format": "decimal with 2 places",
        "rate_format": "decimal with 6 places",
    }
    (OUTPUT_DIR / "validation.json").write_text(
        json.dumps(validation, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )
    print(f"Generated {len(manifest)} Tableau CSV sources in {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
