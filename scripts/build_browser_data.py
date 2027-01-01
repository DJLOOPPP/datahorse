"""为浏览器看板 (reports/tableau/index.html) 生成数据文件。

输入：data/tableau/olist_ads_*.csv（Tableau 工作簿使用的同一套 ADS CSV）
输出：reports/tableau/data/{overview,category,seller,user,payment,fulfillment}.csv + summary.json

口径约定（与 docs/tableau.md / Tableau 工作簿一致）：
- 月度买家数 buyer_count 不能跨月相加，全窗口去重买家取 user 表的 customer_unique_id 去重（93,104）；
- 复购：月度 is_repeat_buyer 合计 1,220；全窗口 is_period_repeat_buyer=1 的去重买家 2,789；
- 商家数 = seller_id 去重（2,945），商家 ID 用全窗口成交额排名稳定匿名化为 Seller 001..N；
- 平均配送天数 = SUM(delivery_seconds_sum) / SUM(eligible_order_count) / 86400；
- 比率一律使用分子和/分母和，禁止对月度比率直接求和或平均。
"""
from collections import defaultdict
from pathlib import Path
import csv
import json

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "tableau"
OUT = ROOT / "reports" / "tableau" / "data"
OUT.mkdir(parents=True, exist_ok=True)


def read(name):
    with (SRC / name).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write(name, fields, rows):
    with (OUT / name).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def val(row, key):
    try:
        return float(row.get(key) or 0)
    except (TypeError, ValueError):
        return 0.0


def main():
    # 经营总览：直接复用 ADS 月度表
    overview = read("olist_ads_overview_month.csv")
    write("overview.csv", list(overview[0].keys()), overview)

    # 商品类目：月 × 类目（ADS 已是该粒度，按 (order_month, category_label) 汇总）
    category = read("olist_ads_category_month.csv")
    cat = defaultdict(lambda: [0.0, 0.0])
    for row in category:
        key = (row["order_month"], row["category_label"])
        cat[key][0] += val(row, "goods_amount")
        cat[key][1] += val(row, "order_count")
    write(
        "category.csv",
        ["order_month", "category_label", "goods_amount", "order_count"],
        [
            {"order_month": k[0], "category_label": k[1],
             "goods_amount": round(v[0], 2), "order_count": round(v[1])}
            for k, v in sorted(cat.items())
        ],
    )

    # 商家：保留全部商家（不截断），按全窗口成交额稳定匿名化为 Seller 001..N
    seller = read("olist_ads_seller_month.csv")
    totals = defaultdict(float)
    for row in seller:
        totals[row["seller_id"]] += val(row, "goods_amount")
    rank = {sid: i + 1 for i, (sid, _) in enumerate(
        sorted(totals.items(), key=lambda kv: (-kv[1], kv[0])))}
    sell_rows = defaultdict(lambda: [0.0, 0.0, 0.0])
    for row in seller:
        key = (row["order_month"], rank[row["seller_id"]])
        sell_rows[key][0] += val(row, "goods_amount")
        sell_rows[key][1] += val(row, "ontime_order_count")
        sell_rows[key][2] += val(row, "eligible_order_count")
    write(
        "seller.csv",
        ["order_month", "seller_id", "goods_amount", "ontime_order_count", "eligible_order_count"],
        [
            {"order_month": k[0], "seller_id": f"Seller {k[1]:03d}",
             "goods_amount": round(v[0], 2), "ontime_order_count": round(v[1]),
             "eligible_order_count": round(v[2])}
            for k, v in sorted(sell_rows.items())
        ],
    )

    # 用户：月度复购/回流人次（全窗口去重值放 summary.json）
    user = read("olist_ads_user_month.csv")
    usr = defaultdict(lambda: [0.0, 0.0])
    for row in user:
        usr[row["order_month"]][0] += val(row, "is_repeat_buyer")
        usr[row["order_month"]][1] += val(row, "is_returning_buyer")
    write(
        "user.csv",
        ["order_month", "repeat_buyers", "returning_buyers"],
        [
            {"order_month": month, "repeat_buyers": round(v[0]),
             "returning_buyers": round(v[1])}
            for month, v in sorted(usr.items())
        ],
    )

    # 支付：月 × 支付方式
    payment = read("olist_ads_payment_month.csv")
    pay = defaultdict(lambda: [0.0, 0.0])
    for row in payment:
        key = (row["order_month"], row["payment_type"])
        pay[key][0] += val(row, "payment_amount")
        pay[key][1] += val(row, "payment_count")
    write(
        "payment.csv",
        ["order_month", "payment_type", "payment_amount", "payment_count"],
        [
            {"order_month": k[0], "payment_type": k[1],
             "payment_amount": round(v[0], 2), "payment_count": round(v[1])}
            for k, v in sorted(pay.items())
        ],
    )

    # 履约：月 × 州，额外带 delivery_seconds_sum 供平均配送天数使用
    fulfillment = read("olist_ads_fulfillment_month.csv")
    ful = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    for row in fulfillment:
        key = (row["order_month"], row["customer_state"])
        ful[key][0] += val(row, "order_count")
        ful[key][1] += val(row, "eligible_order_count")
        ful[key][2] += val(row, "ontime_order_count")
        ful[key][3] += val(row, "delivery_seconds_sum")
    write(
        "fulfillment.csv",
        ["order_month", "customer_state", "order_count", "eligible_order_count",
         "ontime_order_count", "delivery_seconds_sum"],
        [
            {"order_month": k[0], "customer_state": k[1],
             "order_count": round(v[0]), "eligible_order_count": round(v[1]),
             "ontime_order_count": round(v[2]), "delivery_seconds_sum": round(v[3])}
            for k, v in sorted(ful.items())
        ],
    )

    # 全窗口汇总指标（KPI 唯一来源，避免前端把月度值相加冒充去重值）
    months = [row["order_month"] for row in overview]
    goods = sum(val(row, "goods_amount") for row in overview)
    orders = sum(val(row, "order_count") for row in overview)
    ontime = sum(val(row, "ontime_order_count") for row in fulfillment)
    eligible = sum(val(row, "eligible_order_count") for row in fulfillment)
    summary = {
        "source": "data/tableau/olist_ads_*.csv",
        "months": months,
        "month_count": len(months),
        "window": {"start": months[0], "end": months[-1]},
        "goods_amount": round(goods, 2),
        "order_count": round(orders),
        "buyer_count_distinct": len({row["customer_unique_id"] for row in user}),
        "buyer_count_monthly_sum": round(sum(val(row, "buyer_count") for row in overview)),
        "avg_order_value": round(goods / orders, 2) if orders else None,
        "repeat_buyers_full_window": len(
            {row["customer_unique_id"] for row in user if row["is_period_repeat_buyer"] == "1"}),
        "returning_buyers_full_window": len(
            {row["customer_unique_id"] for row in user if row["is_returning_buyer"] == "1"}),
        "repeat_buyers_monthly_sum": round(sum(usr[m][0] for m in usr)),
        "returning_buyers_monthly_sum": round(sum(usr[m][1] for m in usr)),
        "category_count": len({row["category_label"] for row in category}),
        "seller_count": len(totals),
        "state_count": len({row["customer_state"] for row in fulfillment}),
        "payment_type_count": len({row["payment_type"] for row in payment}),
        "payment_amount": round(sum(val(row, "payment_amount") for row in payment), 2),
        "payment_count": round(sum(val(row, "payment_count") for row in payment)),
        "ontime_orders": round(ontime),
        "eligible_orders": round(eligible),
        "ontime_rate": round(ontime / eligible, 4) if eligible else None,
        "avg_delivery_days": round(
            sum(val(row, "delivery_seconds_sum") for row in fulfillment) / eligible / 86400, 2
        ) if eligible else None,
        "notes": [
            "buyer_count 为每月去重买家数，不可跨月相加；全窗口去重买家见 buyer_count_distinct",
            "复购：月度 is_repeat_buyer 合计；全窗口 is_period_repeat_buyer=1 去重买家",
            "商家数 = seller_id 去重；商家 ID 按全窗口成交额排名稳定匿名化为 Seller 001..N",
            "比率一律分子和/分母和；平均配送天数用 delivery_seconds_sum，不使用 avg_delivery_days 平均值",
        ],
    }
    (OUT / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("Generated browser data from data/tableau:")
    for name in ["overview.csv", "category.csv", "seller.csv", "user.csv", "payment.csv",
                 "fulfillment.csv"]:
        rows = sum(1 for _ in (OUT / name).open(encoding="utf-8")) - 1
        print(f"  {name}: {rows} rows")
    print(f"  summary.json: buyers={summary['buyer_count_distinct']} "
          f"repeat={summary['repeat_buyers_full_window']} sellers={summary['seller_count']}")


if __name__ == "__main__":
    main()
