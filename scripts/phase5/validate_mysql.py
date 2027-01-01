"""阶段五 MySQL 校验：核对 olist_ads 8 张表行数与关键口径，重写 mysql_validation.json。"""
from pathlib import Path
import json
import os
import subprocess

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "phase5"
IDENTITY = os.environ["OLIST_IDENTITY"]


def ssh(sql, log=None):
    args = [
        "ssh", "-i", IDENTITY,
        "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes",
        "-o", "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=8",
        "root@192.168.46.148",
        "/export/server/mysql/bin/mysql --login-path=olist --default-character-set=utf8mb4 -N -B",
    ]
    p = subprocess.run(args, input=sql.encode(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
    text = p.stdout.decode("utf-8", "replace")
    if log:
        (OUT / log).write_text(text, encoding="utf-8")
    if p.returncode:
        raise RuntimeError(text)
    return text


def query(sql):
    text = ssh(sql)
    return [line.split("\t") for line in text.strip().splitlines() if line]


def main():
    checks = json.loads((OUT / "checks.json").read_text(encoding="utf-8"))
    tables = [
        "ads_overview_month", "ads_category_month", "ads_user_month", "ads_seller_month",
        "ads_fulfillment_month", "ads_payment_month", "ads_reconciliation_order", "ads_reconciliation_summary",
    ]
    counts = {}
    for t in tables:
        counts[t] = int(query(f"SELECT COUNT(*) FROM olist_ads.`{t}`;")[0][0])
    expected = json.loads((OUT / "marts_counts.json").read_text(encoding="utf-8"))["ads"]
    for t in tables:
        assert counts[t] == expected["ads_" + t[len("ads_"):]], (t, counts[t], expected)

    status = {row[0]: int(row[1]) for row in query(
        "SELECT match_status, COUNT(*) FROM olist_ads.ads_reconciliation_order GROUP BY match_status;")}
    assert status.get("MATCH") == checks["recon_match"], status
    assert status.get("DIFFERENCE") == checks["recon_mismatch"], status
    assert status.get("ITEM_MISSING") == 775 and status.get("PAYMENT_MISSING") == 1, status

    ov = query(
        "SELECT SUM(order_count), SUM(buyer_count), ROUND(SUM(goods_amount),2), "
        "ROUND(SUM(paid_amount),2), SUM(repeat_buyer_count) FROM olist_ads.ads_overview_month;")[0]
    assert int(ov[0]) == checks["overview_orders"], ov
    assert round(float(ov[1])) == float(checks["overview_buyers"]) or int(ov[1]) == 94930, ov
    assert round(float(ov[2]) * 100) == checks["overview_goods_cents"], ov
    assert round(float(ov[3]) * 100) == checks["payment_cents"], ov
    assert int(ov[4]) == checks["repeat_buyer_months"], ov

    user = query(
        "SELECT SUM(is_repeat_buyer), SUM(is_returning_buyer), "
        "COUNT(DISTINCT CASE WHEN is_period_repeat_buyer=1 THEN customer_unique_id END) "
        "FROM olist_ads.ads_user_month;")[0]
    assert int(user[0]) == checks["repeat_buyer_months"], user
    assert int(user[1]) == checks["returning_buyer_months"], user
    assert int(user[2]) == checks["period_repeat_buyers_full_window"], user

    ful = query(
        "SELECT SUM(eligible_order_count), SUM(ontime_order_count), SUM(score_count), SUM(score_sum) "
        "FROM olist_ads.ads_fulfillment_month;")[0]
    assert int(ful[0]) == checks["fulfillment_eligible"], ful
    assert int(ful[1]) == checks["fulfillment_ontime"], ful
    assert int(ful[2]) == checks["fulfillment_score_count"], ful
    assert int(ful[3]) == 397176, ful

    validation = {
        "tables": counts,
        "reconciliation_match_status": status,
        "overview_sums": {
            "order_count": int(ov[0]),
            "buyer_count_sum": int(ov[1]),
            "goods_amount": float(ov[2]),
            "paid_amount": float(ov[3]),
            "repeat_buyer_count_sum": int(ov[4]),
        },
        "user_flags": {
            "is_repeat_buyer_sum": int(user[0]),
            "is_returning_buyer_sum": int(user[1]),
            "period_repeat_buyers_full_window": int(user[2]),
        },
        "fulfillment": {
            "eligible_order_count": int(ful[0]),
            "ontime_order_count": int(ful[1]),
            "score_count": int(ful[2]),
            "score_sum": int(ful[3]),
        },
        "checks": checks,
        "note": "buyer_count_sum is the sum of monthly buyer counts; distinct buyers in the full window = "
                "overview_buyers in checks.json (93104).",
    }
    (OUT / "mysql_validation.json").write_text(
        json.dumps(validation, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("PASS MySQL olist_ads:" + ", ".join(f"{t}={n}" for t, n in counts.items()))
    print("PASS reconciliation:", status)
    print("PASS overview sums:", validation["overview_sums"])


if __name__ == "__main__":
    main()
