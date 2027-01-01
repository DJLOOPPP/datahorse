#!/usr/bin/env python3
"""Build DWS + ADS marts on Spark (executed on hadoop03 as the hadoop user).

Reads the DWD Parquet snapshot from HDFS, computes the 9 DWS tables and the 8
ADS tables, writes Parquet back to HDFS, exports ADS CSV files for MySQL and
Tableau, and emits Hive DDL + validation counts. Run through
scripts/phase5_build_ads.py so paths, identity and downloads are handled.
"""
import json
import os
import sys
from decimal import Decimal

from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql.types import (
    BooleanType, ByteType, DateType, DecimalType, DoubleType, FloatType,
    IntegerType, LongType, ShortType, StringType, TimestampType,
)

BASE = sys.argv[1] if len(sys.argv) > 1 else "hdfs://hadoop01:8020/user/hadoop/olist4/load_20261227_020058"
MART = "hdfs://hadoop01:8020/user/hadoop/olist4/marts_20261227"
CSV_DIR = "file:///tmp/olist_marts_csv"
LOCAL_DIR = "/tmp/olist_marts_csv"
WIN_START, WIN_END = "2017-01", "2018-08"

D2 = DecimalType(24, 2)
D6 = DecimalType(24, 6)
D28 = DecimalType(28, 2)


def doc_to_hive(dtype):
    if isinstance(dtype, DecimalType):
        return f"decimal({dtype.precision},{dtype.scale})"
    if isinstance(dtype, StringType):
        return "string"
    if isinstance(dtype, LongType):
        return "bigint"
    if isinstance(dtype, IntegerType):
        return "int"
    if isinstance(dtype, ShortType):
        return "smallint"
    if isinstance(dtype, ByteType):
        return "tinyint"
    if isinstance(dtype, DoubleType):
        return "double"
    if isinstance(dtype, FloatType):
        return "float"
    if isinstance(dtype, BooleanType):
        return "boolean"
    if isinstance(dtype, DateType):
        return "date"
    if isinstance(dtype, TimestampType):
        return "timestamp"
    raise ValueError(f"unsupported type: {dtype}")


def rate(num, den):
    """Null-safe ratio, fixed 6 decimals."""
    return F.when(den > 0, num.cast("double") / den.cast("double")).cast(D6)


def build():
    spark = (
        SparkSession.builder.appName("olist_dws_ads")
        .master("local[2]")
        .config("spark.ui.enabled", "false")
        .config("spark.driver.memory", "1g")
        .config("spark.sql.shuffle.partitions", "4")
        .getOrCreate()
    )
    os.makedirs(LOCAL_DIR, exist_ok=True)

    o = spark.read.parquet(BASE + "/dwd_order")
    i = spark.read.parquet(BASE + "/dwd_order_item")
    p = spark.read.parquet(BASE + "/dwd_payment")
    f = spark.read.parquet(BASE + "/dwd_fulfillment")
    rec = spark.read.parquet(BASE + "/dwd_reconciliation")

    od = o.filter(F.col("order_status") == "delivered")
    id_ = i.filter(F.col("order_status") == "delivered")
    fd = f.filter(F.col("order_status") == "delivered")

    window = od.filter(F.col("order_month").between(WIN_START, WIN_END))
    win_ids = window.select("order_id")
    wi = id_.join(win_ids, "order_id", "inner")

    # ---------------- DWS ----------------
    # 1) dws_order_wide: all-history order wide table
    rec_cols = rec.select(
        "order_id", "item_rows", "payment_rows", "seller_count", "single_seller_id",
        "goods_amount", "freight_amount", "due_amount", "paid_amount", "gap_amount", "match_status",
    )
    ful_cols = f.select(
        "order_id", "representative_score", "representative_review_id", "eligible",
        "handoff_seconds", "delay_days", "delivery_seconds",
    )
    wide = (
        o.join(rec_cols, "order_id", "left")
        .join(ful_cols, "order_id", "left")
        .withColumn("is_ontime", F.when((F.col("eligible") == 1) & (F.col("delay_days") <= 0), 1).otherwise(0))
        .withColumn("is_late", F.when((F.col("eligible") == 1) & (F.col("delay_days") > 0), 1).otherwise(0))
        .withColumn("delivery_days", F.when(F.col("eligible") == 1, F.col("delivery_seconds").cast("double") / 86400.0).cast(D6))
        .withColumn("handoff_hours", F.when(F.col("handoff_seconds").isNotNull(), F.col("handoff_seconds").cast("double") / 3600.0).cast(D6))
        .orderBy("order_id")
    )

    # 2) dws_trade_month: delivered window, monthly additive measures
    m = window.groupBy("order_month").agg(
        F.countDistinct("order_id").alias("order_count"),
        F.countDistinct("customer_unique_id").alias("buyer_count"),
    )
    g = wi.groupBy("order_month").agg(
        F.sum("price").cast(D2).alias("goods_amount"),
        F.sum("freight_value").cast(D2).alias("freight_amount"),
        F.count("order_item_id").cast("bigint").alias("item_count"),
    )
    paid = (
        p.join(window.select("order_id", F.col("order_month").alias("win_month")), "order_id", "inner")
        .groupBy(F.col("win_month").alias("order_month"))
        .agg(F.sum("payment_value").cast(D2).alias("paid_amount"))
    )
    trade = (
        m.join(g, "order_month", "left")
        .join(paid, "order_month", "left")
        .select(
            "order_month", "order_count", "buyer_count",
            F.coalesce("goods_amount", F.lit(0).cast(D2)).alias("goods_amount"),
            F.coalesce("freight_amount", F.lit(0).cast(D2)).alias("freight_amount"),
            F.coalesce("item_count", F.lit(0).cast("bigint")).alias("item_count"),
            F.coalesce("paid_amount", F.lit(0).cast(D2)).alias("paid_amount"),
        )
        .orderBy("order_month")
    )

    # 3) dws_category_month: clean month x category grain (no categorical padding)
    cat = wi.groupBy("order_month", "category_label").agg(
        F.sum("price").cast(D2).alias("goods_amount"),
        F.sum("freight_value").cast(D2).alias("freight_amount"),
        F.count("order_item_id").cast("bigint").alias("item_count"),
        F.countDistinct("order_id").cast("bigint").alias("order_count"),
    ).orderBy("order_month", "category_label")

    # 4) dws_user_month: user x active month with first/returning/period-repeat flags
    first = window.groupBy("customer_unique_id").agg(F.min("order_month").alias("first_order_month"))
    um_orders = window.groupBy("customer_unique_id", "order_month").agg(
        F.countDistinct("order_id").alias("order_count")
    )
    um_goods = wi.groupBy("customer_unique_id", "order_month").agg(
        F.sum("price").cast(D2).alias("goods_amount")
    )
    period_repeat = (
        window.groupBy("customer_unique_id")
        .agg(F.countDistinct("order_id").alias("period_orders"))
        .filter(F.col("period_orders") >= 2)
        .select("customer_unique_id")
        .withColumn("is_period_repeat_buyer", F.lit(1))
    )
    um = (
        um_orders.join(first, "customer_unique_id")
        .join(um_goods, ["customer_unique_id", "order_month"], "left")
        .join(period_repeat, "customer_unique_id", "left")
        .select(
            "customer_unique_id", "order_month", "order_count", "first_order_month",
            F.coalesce("goods_amount", F.lit(0).cast(D2)).alias("goods_amount"),
            F.when(F.col("order_count") >= 2, 1).otherwise(0).cast("int").alias("is_repeat_buyer"),
            F.when(F.col("order_month") > F.col("first_order_month"), 1).otherwise(0).cast("int").alias("is_returning_buyer"),
            F.coalesce("is_period_repeat_buyer", F.lit(0)).cast("int").alias("is_period_repeat_buyer"),
            (
                (F.substring("order_month", 1, 4).cast("int") - F.substring("first_order_month", 1, 4).cast("int")) * 12
                + (F.substring("order_month", 6, 2).cast("int") - F.substring("first_order_month", 6, 2).cast("int"))
            ).cast("int").alias("cohort_age_month"),
        )
        .orderBy("customer_unique_id", "order_month")
    )

    # 5) dws_seller_month: seller sales + single-seller service qualification
    seller_sales = wi.groupBy("order_month", "seller_id").agg(
        F.sum("price").cast(D2).alias("goods_amount"),
        F.sum("freight_value").cast(D2).alias("freight_amount"),
        F.count("order_item_id").cast("bigint").alias("item_count"),
        F.countDistinct("order_id").cast("bigint").alias("order_count"),
    )
    sf = (
        window.select("order_id", "order_month")
        .join(
            fd.select("order_id", "seller_count", "single_seller_id", "eligible", "delay_days", "representative_score"),
            "order_id", "inner",
        )
        .filter(F.col("seller_count") == 1)
        .withColumn("is_eligible", F.when(F.col("eligible") == 1, 1).otherwise(0))
        .withColumn("is_ontime", F.when((F.col("eligible") == 1) & (F.col("delay_days") <= 0), 1).otherwise(0))
        .withColumn("scored", F.when((F.col("eligible") == 1) & F.col("representative_score").isNotNull(), 1).otherwise(0))
    )
    ss = (
        sf.groupBy("order_month", "single_seller_id").agg(
            F.countDistinct("order_id").cast("bigint").alias("single_seller_order_count"),
            F.sum("is_eligible").cast("bigint").alias("eligible_order_count"),
            F.sum("is_ontime").cast("bigint").alias("ontime_order_count"),
            F.sum(F.when(F.col("scored") == 1, F.col("representative_score")).otherwise(0)).cast("bigint").alias("score_sum"),
            F.sum("scored").cast("bigint").alias("score_count"),
        )
        .withColumnRenamed("single_seller_id", "seller_id")
    )
    seller = (
        seller_sales.join(ss, ["order_month", "seller_id"], "left")
        .select(
            "order_month", "seller_id", "goods_amount", "freight_amount", "item_count", "order_count",
            F.coalesce("single_seller_order_count", F.lit(0)).cast("bigint").alias("single_seller_order_count"),
            F.coalesce("eligible_order_count", F.lit(0)).cast("bigint").alias("eligible_order_count"),
            F.coalesce("ontime_order_count", F.lit(0)).cast("bigint").alias("ontime_order_count"),
            F.coalesce("score_sum", F.lit(0)).cast("bigint").alias("score_sum"),
            F.coalesce("score_count", F.lit(0)).cast("bigint").alias("score_count"),
        )
        .orderBy("order_month", "seller_id")
    )

    # 6) dws_fulfillment_month: state x month, eligible-only quality metrics
    valid = (
        fd.join(window.select("order_id"), "order_id", "inner")
        .withColumn("is_eligible", F.when(F.col("eligible") == 1, 1).otherwise(0))
        .withColumn("is_ontime", F.when((F.col("eligible") == 1) & (F.col("delay_days") <= 0), 1).otherwise(0))
        .withColumn("is_late", F.when((F.col("eligible") == 1) & (F.col("delay_days") > 0), 1).otherwise(0))
        .withColumn("scored", F.when((F.col("eligible") == 1) & F.col("representative_score").isNotNull(), 1).otherwise(0))
        .withColumn("has_handoff", F.when(F.col("handoff_seconds").isNotNull(), 1).otherwise(0))
    )
    ful = (
        valid.groupBy("order_month", "customer_state").agg(
            F.countDistinct("order_id").cast("bigint").alias("order_count"),
            F.sum("is_eligible").cast("bigint").alias("eligible_order_count"),
            F.sum("is_ontime").cast("bigint").alias("ontime_order_count"),
            F.sum("is_late").cast("bigint").alias("late_order_count"),
            F.coalesce(
                F.sum(F.when(F.col("is_eligible") == 1, F.col("delivery_seconds")).otherwise(F.lit(None).cast("bigint"))),
                F.lit(0).cast("bigint"),
            ).alias("delivery_seconds_sum"),
            F.coalesce(
                F.sum(F.when(F.col("has_handoff") == 1, F.col("handoff_seconds")).otherwise(F.lit(None).cast("bigint"))),
                F.lit(0).cast("bigint"),
            ).alias("handoff_seconds_sum"),
            F.sum("has_handoff").cast("bigint").alias("handoff_count"),
            F.sum(F.when(F.col("scored") == 1, F.col("representative_score")).otherwise(0)).cast("bigint").alias("score_sum"),
            F.sum("scored").cast("bigint").alias("score_count"),
        )
        .orderBy("order_month", "customer_state")
    )

    # 7) dws_payment_month: payment record grain, window orders
    pay = (
        p.join(window.select("order_id", F.col("order_month").alias("win_month")), "order_id", "inner")
        .groupBy(F.col("win_month").alias("order_month"), "payment_type")
        .agg(
            F.sum("payment_value").cast(D2).alias("payment_amount"),
            F.count("payment_sequential").cast("bigint").alias("payment_count"),
            F.countDistinct("order_id").cast("bigint").alias("order_count"),
        )
        .orderBy("order_month", "payment_type")
    )

    # 8) dws_recon_order: all-history order-level reconciliation detail
    recon_order = rec.orderBy("order_id")

    # 9) dws_recon_month: month x status x match summary (measured groups only)
    recon_month = (
        rec.dropna(subset=["order_month", "order_status", "match_status"])
        .groupBy("order_month", "order_status", "match_status")
        .agg(
            F.countDistinct("order_id").cast("bigint").alias("order_count"),
            F.sum("due_amount").cast(D28).alias("due_amount"),
            F.sum("paid_amount").cast(D28).alias("paid_amount"),
            F.sum("gap_amount").cast(D28).alias("gap_amount"),
        )
        .orderBy("order_month", "order_status", "match_status")
    )

    dws = [
        ("dws_order_wide", wide),
        ("dws_trade_month", trade),
        ("dws_category_month", cat),
        ("dws_user_month", um),
        ("dws_seller_month", seller),
        ("dws_fulfillment_month", ful),
        ("dws_payment_month", pay),
        ("dws_recon_order", recon_order),
        ("dws_recon_month", recon_month),
    ]

    # ---------------- ADS ----------------
    # Overview adds avg_order_value and monthly repeat buyers (order_count>=2 that month)
    repeat_month = um.filter(F.col("order_count") >= 2).groupBy("order_month").agg(
        F.countDistinct("customer_unique_id").cast("bigint").alias("repeat_buyer_count")
    )
    overview = (
        trade.join(repeat_month, "order_month", "left")
        .select(
            "order_month", "order_count", "buyer_count", "goods_amount", "freight_amount", "item_count", "paid_amount",
            (F.col("goods_amount") / F.col("order_count")).cast(D6).alias("avg_order_value"),
            F.coalesce("repeat_buyer_count", F.lit(0)).cast("bigint").alias("repeat_buyer_count"),
        )
        .orderBy("order_month")
    )

    ads_category = cat.withColumn(
        "contribution_rate",
        (F.col("goods_amount") / F.sum("goods_amount").over(Window.partitionBy("order_month"))).cast(D6),
    )

    ads_seller = seller.select(
        "order_month", "seller_id", "goods_amount", "freight_amount", "item_count", "order_count",
        "single_seller_order_count", "eligible_order_count", "ontime_order_count",
        rate(F.col("score_sum"), F.col("score_count")).alias("avg_score"),
        rate(F.col("ontime_order_count"), F.col("eligible_order_count")).alias("ontime_rate"),
        "score_sum", "score_count",
    )

    ads_fulfillment = ful.select(
        "order_month", "customer_state", "order_count", "eligible_order_count", "ontime_order_count", "late_order_count",
        rate(F.col("delivery_seconds_sum"), F.col("eligible_order_count") * 86400).alias("avg_delivery_days"),
        rate(F.col("handoff_seconds_sum"), F.col("handoff_count") * 3600).alias("avg_handoff_hours"),
        rate(F.col("score_sum"), F.col("score_count")).alias("avg_score"),
        "score_count",
        rate(F.col("ontime_order_count"), F.col("eligible_order_count")).alias("ontime_rate"),
        "delivery_seconds_sum", "handoff_seconds_sum", "handoff_count", "score_sum",
    )

    ads_payment = pay.withColumn(
        "payment_share",
        (F.col("payment_amount") / F.sum("payment_amount").over(Window.partitionBy("order_month"))).cast(D6),
    )

    ads = [
        ("ads_overview_month", overview),
        ("ads_category_month", ads_category),
        ("ads_user_month", um),
        ("ads_seller_month", ads_seller),
        ("ads_fulfillment_month", ads_fulfillment),
        ("ads_payment_month", ads_payment),
        ("ads_reconciliation_order", recon_order),
        ("ads_reconciliation_summary", recon_month),
    ]

    # ---------------- checks ----------------
    def agg1(df, expr):
        return df.agg(expr).first()[0]

    checks = {
        "overview_orders": int(agg1(trade, F.sum("order_count"))),
        "overview_goods_cents": int(agg1(trade, F.sum("goods_amount")) * 100),
        "overview_buyers": int(agg1(window, F.countDistinct("customer_unique_id"))),
        "category_goods_cents": int(agg1(cat, F.sum("goods_amount")) * 100),
        "user_rows": um.count(),
        "seller_rows": seller.count(),
        "fulfillment_eligible": int(agg1(valid, F.sum("is_eligible"))),
        "fulfillment_ontime": int(agg1(valid, F.sum("is_ontime"))),
        "payment_cents": int(agg1(pay, F.sum("payment_amount")) * 100),
        "recon_orders": rec.count(),
        "recon_match": rec.filter(F.col("match_status") == "MATCH").count(),
        "recon_mismatch": rec.filter(F.col("match_status") == "DIFFERENCE").count(),
        "category_rows": cat.count(),
        "fulfillment_rows": ful.count(),
        "payment_rows": pay.count(),
        "recon_summary_rows": recon_month.count(),
        "repeat_buyer_months": int(agg1(overview, F.sum("repeat_buyer_count"))),
        "returning_buyer_months": int(agg1(um, F.sum("is_returning_buyer"))),
        "period_repeat_buyers_full_window": int(um.filter(F.col("is_period_repeat_buyer") == 1).select("customer_unique_id").distinct().count()),
        "fulfillment_score_count": int(agg1(ful, F.sum("score_count"))),
        "fulfillment_handoff_count": int(agg1(ful, F.sum("handoff_count"))),
    }
    expected = {
        "overview_orders": 96211,
        "overview_goods_cents": 1318102713,
        "overview_buyers": 93104,
        "category_goods_cents": 1318102713,
        "user_rows": 94930,
        "seller_rows": 15938,
        "fulfillment_eligible": 96203,
        "fulfillment_ontime": 89672,
        "payment_cents": 1537587544,
        "recon_orders": 99441,
        "recon_match": 98089,
        "recon_mismatch": 576,
        "category_rows": 1241,
        "fulfillment_rows": 533,
        "payment_rows": 80,
        "recon_summary_rows": 188,
        "repeat_buyer_months": 1220,
        "returning_buyer_months": 1826,
        "period_repeat_buyers_full_window": 2789,
        "fulfillment_score_count": 95560,
    }
    for key, want in expected.items():
        if checks[key] != want:
            raise AssertionError(f"check {key}: expected {want}, got {checks[key]}")

    counts = {
        "dws": {name: df.count() for name, df in dws},
        "ads": {name: df.count() for name, df in ads},
    }
    print("COUNTS " + json.dumps(counts, sort_keys=True), flush=True)

    # ---------------- write HDFS parquet ----------------
    for name, df in dws:
        df.write.mode("overwrite").format("parquet").save(f"{MART}/dws/{name}")
    for name, df in ads:
        df.write.mode("overwrite").format("parquet").save(f"{MART}/ads/{name}")

    # ---------------- Hive DDL for all marts ----------------
    ddl = ["-- Generated by scripts/phase5/spark_dws_ads.py", "CREATE DATABASE IF NOT EXISTS olist_dw;", "USE olist_dw;", ""]
    for layer, tables in (("dws", dws), ("ads", ads)):
        for name, df in tables:
            cols = ",\n".join(f"  `{field.name}` {doc_to_hive(field.dataType)}" for field in df.schema.fields)
            ddl.append(f"DROP TABLE IF EXISTS olist_dw.{name};")
            ddl.append(f"CREATE EXTERNAL TABLE olist_dw.{name} (\n{cols}\n) STORED AS PARQUET LOCATION '{MART}/{layer}/{name}';")
            ddl.append("")
    with open(os.path.join(LOCAL_DIR, "hive_ddl.sql"), "w", encoding="utf8") as handle:
        handle.write("\n".join(ddl))

    # ---------------- export ADS CSV for MySQL / Tableau ----------------
    for name, df in ads:
        df.coalesce(1).write.mode("overwrite").option("header", "true").csv(f"{CSV_DIR}/{name}")

    with open(os.path.join(LOCAL_DIR, "checks.json"), "w", encoding="utf8") as handle:
        json.dump(checks, handle, indent=2)
    with open(os.path.join(LOCAL_DIR, "marts_counts.json"), "w", encoding="utf8") as handle:
        json.dump(counts, handle, indent=2)

    print("CHECKS " + json.dumps(checks, sort_keys=True), flush=True)
    print("ALL_CHECKS_PASS", flush=True)
    spark.stop()


if __name__ == "__main__":
    build()
