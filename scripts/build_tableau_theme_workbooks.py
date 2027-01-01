#!/usr/bin/env python3
"""Build real Tableau workbooks from the ADS CSV files in data/tableau.

Each theme workbook connects directly to its real ADS CSV (no perf_gantt-style
bridge table), exposes the real ADS fields plus a few weighted calculated
fields, and contains worksheets plus one dashboard styled after the reference
poster (teal banner, KPI cards, pill section titles, white chart cards).
"""
from __future__ import annotations

from pathlib import Path
import csv
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "tableau"
OUT_DIR = ROOT / "reports" / "phase6" / "workbooks"
ROOT_TWB = ROOT / "reports" / "phase6" / "Olist-Commerce-DW.twb"

TEXT_COLS = {
    "order_month", "first_order_month", "order_month_date", "customer_unique_id",
    "seller_id", "category_label", "customer_state", "payment_type",
    "order_id", "single_seller_id", "order_status", "match_status", "purchase_date",
}
NUMERIC_DIM_COLS = {"cohort_age_month"}

REMOTE = {
    "string": (129, "Count"),
    "integer": (20, "Sum"),
    "real": (5, "Sum"),
    "date": (7, "Year"),
}

# Poster palette (sampled from the reference viz_.pdf and pushed for stronger
# contrast: saturated deep teal marks/banner, whiter cards on a visible grey-blue
# page, near-black ink and darker muted labels)
TEAL = "#0E9FB4"
TEAL_DARK = "#0A7E90"
TEAL_SOFT = "#D8F0F5"
TEXT_DARK = "#13212B"
TEXT_MUTED = "#5C6E76"
BG = "#E6EEF0"
CARD = "#FFFFFF"
BORDER = "#D3E0E3"
FONT = "Microsoft YaHei"

NS_UI = "http://www.tableausoftware.com/xml/user"
ET.register_namespace("user", NS_UI)


def D(name):
    return (name, "dim")


def S(name):
    return (name, "sum")


def U(name):
    return (name, "usr")


def C(name):
    return (name, "ctd")


THEMES = [
    {
        "slug": "overview",
        "dashboard": "经营总览",
        "ds": "ADS_Overview",
        "caption": "Olist 经营总览（ADS 月度）",
        "file": "olist_ads_overview_month.csv",
        "table": "olist_ads_overview_month",
        "description": "数据来源：reports/phase5/ads_overview_month.csv（ADS 月度经营汇总，共 20 个月）。商品成交额与订单量按月汇总；复购买家为当月下单 2 单及以上的买家数。",
        "note": "口径：商品成交额=SUM(goods_amount)；成交订单=SUM(order_count)；客单价=商品成交额/成交订单。",
        "calcs": [
            {"name": "客单价（加权）", "dtype": "real", "default_format": "n#,##0.00",
             "formula": "IF SUM([order_count]) = 0 THEN NULL ELSE SUM([goods_amount]) / SUM([order_count]) END"},
        ],
        "kpis": [
            {"label": "商品成交额", "field": S("goods_amount")},
            {"label": "成交订单", "field": S("order_count")},
            {"label": "月度买家合计", "field": S("buyer_count")},
            {"label": "客单价（加权）", "field": U("客单价（加权）")},
        ],
        "pills": [("月度趋势 · ", "商品成交额"), ("月度趋势 · ", "订单量"), ("月度趋势 · ", "客单价")],
        "sheets": [
            {"name": "月度商品成交额", "mark": "Area", "cols": [D("order_month")], "rows": [S("goods_amount")],
             "hide_axes": ["rows"], "mark_color": "#7FD5E0"},
            {"name": "月度订单量", "mark": "Bar", "cols": [D("order_month")], "rows": [S("order_count")],
             "hide_axes": ["rows"]},
            {"name": "月度客单价", "mark": "Bar", "cols": [D("order_month")], "rows": [U("客单价（加权）")],
             "hide_axes": ["rows"]},
        ],
    },
    {
        "slug": "category",
        "dashboard": "商品类目",
        "ds": "ADS_Category",
        "caption": "Olist 商品类目（ADS 月度类目）",
        "file": "olist_ads_category_month.csv",
        "table": "olist_ads_category_month",
        "description": "数据来源：reports/phase5/ads_category_month.csv。类目成交额排名为 20 个月商品成交额之和；类目贡献率 = 该类目商品额 / 同月全部类目商品额（按月 FIXED 汇总，全期金额加权）。",
        "note": "口径：类目贡献率=类目成交额/同月全部类目成交额（FIXED 汇总）；图表展示全期成交额 Top12 类目。",
        "calcs": [
            {"name": "类目贡献率（全期）", "dtype": "real", "default_format": "p0.0%",
             "formula": "IF SUM({FIXED [order_month_date] : SUM([goods_amount])}) = 0 THEN NULL ELSE SUM([goods_amount]) / SUM({FIXED [order_month_date] : SUM([goods_amount])}) END"},
            {"name": "头部类目成交额", "dtype": "real", "default_format": "n#,##0",
             "formula": "MAX({FIXED [category_label] : SUM([goods_amount])})"},
        ],
        "kpis": [
            {"label": "商品成交额", "field": S("goods_amount")},
            {"label": "类目数", "field": C("category_label")},
            {"label": "头部类目成交额", "field": U("头部类目成交额")},
            {"label": "覆盖月数", "field": C("order_month")},
        ],
        "pills": [("类目 · ", "成交额排名"), ("类目 · ", "贡献率排名"), ("类目月度 · ", "明细")],
        "sheets": [
            {"name": "类目成交额排名", "mark": "Bar", "rows": [D("category_label")], "cols": [S("goods_amount")],
             "sort": (D("category_label"), S("goods_amount"), "DESC"),
             "top_n": (D("category_label"), S("goods_amount"), 12),
             "text": S("goods_amount"), "show_labels": True, "hide_axes": ["cols"], "header_width": 225},
            {"name": "类目贡献率排名", "mark": "Bar", "rows": [D("category_label")], "cols": [U("类目贡献率（全期）")],
             "sort": (D("category_label"), U("类目贡献率（全期）"), "DESC"),
             "top_n": (D("category_label"), S("goods_amount"), 12),
             "text": U("类目贡献率（全期）"), "show_labels": True, "hide_axes": ["cols"], "header_width": 225},
            {"name": "类目月度明细", "mark": "Circle", "rows": [D("category_label")], "cols": [D("order_month")],
             "size": S("goods_amount"),
             "sort": (D("category_label"), S("goods_amount"), "DESC"),
             "top_n": (D("category_label"), S("goods_amount"), 12),
             "hide_axes": ["cols"], "header_width": 225, "rotate_cols": True},
        ],
    },
    {
        "slug": "user",
        "dashboard": "用户复购",
        "ds": "ADS_User",
        "caption": "Olist 用户复购（ADS 用户月度）",
        "file": "olist_ads_user_month.csv",
        "table": "olist_ads_user_month",
        "description": "数据来源：reports/phase5/ads_user_month.csv。月度复购买家 = 当月下单量 >= 2 的去重买家数；首购群成交额按 first_order_month 汇总；cohort_age_month 为订单月相对首购月的月龄。",
        "note": "口径：月度复购买家=当月下单≥2单的去重买家；全窗口复购买家=全窗口下单≥2单（2,789）。",
        "calcs": [
            {"name": "全窗口复购买家标识", "dtype": "string",
             "formula": "IF [is_period_repeat_buyer] = 1 THEN [customer_unique_id] END"},
        ],
        "kpis": [
            {"label": "月度复购买家合计", "field": S("is_repeat_buyer")},
            {"label": "回流买家合计", "field": S("is_returning_buyer")},
            {"label": "全窗口复购买家", "field": C("全窗口复购买家标识")},
            {"label": "去重买家数", "field": C("customer_unique_id")},
        ],
        "pills": [("月度 · ", "复购买家"), ("首购群 · ", "成交额"), ("首购群 · ", "订单量")],
        "sheets": [
            {"name": "月度复购买家", "mark": "Bar", "cols": [D("order_month")], "rows": [S("is_repeat_buyer")],
             "hide_axes": ["rows"]},
            {"name": "首购群成交额", "mark": "Bar", "rows": [D("first_order_month")], "cols": [S("goods_amount")],
             "hide_axes": ["cols"], "header_width": 80},
            {"name": "首购群订单量", "mark": "Bar", "rows": [D("first_order_month")], "cols": [S("order_count")],
             "hide_axes": ["cols"], "header_width": 80},
        ],
    },
    {
        "slug": "seller",
        "dashboard": "商家绩效",
        "ds": "ADS_Seller",
        "caption": "Olist 商家绩效（ADS 商家月度）",
        "file": "olist_ads_seller_month.csv",
        "table": "olist_ads_seller_month",
        "description": "数据来源：reports/phase5/ads_seller_month.csv。商家准时率 = SUM(ontime_order_count) / SUM(eligible_order_count)；商家平均评分 = SUM(score_sum) / SUM(score_count)。",
        "note": "口径：准时率=Σontime/Σeligible；评分=Σscore_sum/Σscore_count；展示成交额 Top10 商家（ID 取前 8 位）。",
        "calcs": [
            {"name": "商家短ID", "dtype": "string",
             "formula": "LEFT([seller_id], 8)"},
            {"name": "商家准时率", "dtype": "real", "default_format": "p0.0%",
             "formula": "IF SUM([eligible_order_count]) = 0 THEN NULL ELSE SUM([ontime_order_count]) / SUM([eligible_order_count]) END"},
            {"name": "商家平均评分", "dtype": "real", "default_format": "n#,##0.00",
             "formula": "IF SUM([score_count]) = 0 THEN NULL ELSE SUM([score_sum]) / SUM([score_count]) END"},
        ],
        "kpis": [
            {"label": "商家数", "field": C("seller_id")},
            {"label": "商家准时率", "field": U("商家准时率")},
            {"label": "商家平均评分", "field": U("商家平均评分")},
            {"label": "商品成交额", "field": S("goods_amount")},
        ],
        "pills": [("商家 · ", "成交额排名"), ("商家 · ", "准时率排名"), ("商家月度 · ", "成交额")],
        "sheets": [
            {"name": "商家成交额排名", "mark": "Bar", "rows": [D("商家短ID")], "cols": [S("goods_amount")],
             "sort": (D("商家短ID"), S("goods_amount"), "DESC"),
             "top_n": (D("商家短ID"), S("goods_amount"), 10),
             "text": S("goods_amount"), "show_labels": True, "hide_axes": ["cols"], "header_width": 110},
            {"name": "商家准时率排名", "mark": "Bar", "rows": [D("商家短ID")], "cols": [U("商家准时率")],
             "sort": (D("商家短ID"), U("商家准时率"), "DESC"),
             "top_n": (D("商家短ID"), S("goods_amount"), 10),
             "text": U("商家准时率"), "show_labels": True, "hide_axes": ["cols"], "header_width": 110},
            {"name": "商家月度成交额", "mark": "Bar", "cols": [D("order_month")], "rows": [S("goods_amount")],
             "hide_axes": ["rows"]},
        ],
    },
    {
        "slug": "fulfillment",
        "dashboard": "物流履约",
        "ds": "ADS_Fulfillment",
        "caption": "Olist 物流履约（ADS 月度客户州）",
        "file": "olist_ads_fulfillment_month.csv",
        "table": "olist_ads_fulfillment_month",
        "description": "数据来源：reports/phase5/ads_fulfillment_month.csv。履约准时率 = SUM(ontime_order_count) / SUM(eligible_order_count)；平均配送天数 = SUM(delivery_seconds_sum) / SUM(eligible_order_count) / 86400；平均交接小时 = SUM(handoff_seconds_sum) / SUM(handoff_count) / 3600。",
        "note": "口径：准时率=Σontime/Σeligible；配送天数按 eligible 加权；物流评分=Σscore_sum/Σscore_count；展示订单量 Top12 州。",
        "calcs": [
            {"name": "履约准时率", "dtype": "real", "default_format": "p0.0%",
             "formula": "IF SUM([eligible_order_count]) = 0 THEN NULL ELSE SUM([ontime_order_count]) / SUM([eligible_order_count]) END"},
            {"name": "平均配送天数", "dtype": "real", "default_format": "n#,##0.0",
             "formula": "IF SUM([eligible_order_count]) = 0 THEN NULL ELSE SUM([delivery_seconds_sum]) / SUM([eligible_order_count]) / 86400 END"},
            {"name": "平均交接小时", "dtype": "real", "default_format": "n#,##0.0",
             "formula": "IF SUM([handoff_count]) = 0 THEN NULL ELSE SUM([handoff_seconds_sum]) / SUM([handoff_count]) / 3600 END"},
            {"name": "物流平均评分", "dtype": "real", "default_format": "n#,##0.00",
             "formula": "IF SUM([score_count]) = 0 THEN NULL ELSE SUM([score_sum]) / SUM([score_count]) END"},
        ],
        "kpis": [
            {"label": "覆盖州数", "field": C("customer_state")},
            {"label": "履约准时率", "field": U("履约准时率")},
            {"label": "平均配送天数", "field": U("平均配送天数")},
            {"label": "物流平均评分", "field": U("物流平均评分")},
        ],
        "pills": [("各州 · ", "准时率排名"), ("各州 · ", "平均配送天数"), ("履约月度 · ", "准时率")],
        "sheets": [
            {"name": "各州准时率排名", "mark": "Bar", "rows": [D("customer_state")], "cols": [U("履约准时率")],
             "sort": (D("customer_state"), U("履约准时率"), "DESC"),
             "top_n": (D("customer_state"), S("order_count"), 12),
             "text": U("履约准时率"), "show_labels": True, "hide_axes": ["cols"], "header_width": 46},
            {"name": "各州平均配送天数", "mark": "Bar", "rows": [D("customer_state")], "cols": [U("平均配送天数")],
             "sort": (D("customer_state"), U("平均配送天数"), "DESC"),
             "top_n": (D("customer_state"), S("order_count"), 12),
             "text": U("平均配送天数"), "show_labels": True, "hide_axes": ["cols"], "header_width": 46},
            {"name": "履约月度准时率", "mark": "Bar", "cols": [D("order_month")], "rows": [U("履约准时率")],
             "hide_axes": ["rows"]},
        ],
    },
    {
        "slug": "payment",
        "dashboard": "支付结构",
        "ds": "ADS_Payment",
        "caption": "Olist 支付结构（ADS 月度支付方式）",
        "file": "olist_ads_payment_month.csv",
        "table": "olist_ads_payment_month",
        "description": "数据来源：reports/phase5/ads_payment_month.csv。支付方式金额与支付笔数按月汇总；payment_share 为各月内支付方式的金额份额。",
        "note": "口径：支付金额=SUM(payment_amount)；支付笔数=SUM(payment_count)；共 4 种支付方式。",
        "calcs": [
            {"name": "平均单笔支付", "dtype": "real", "default_format": "n#,##0.00",
             "formula": "IF SUM([payment_count]) = 0 THEN NULL ELSE SUM([payment_amount]) / SUM([payment_count]) END"},
        ],
        "kpis": [
            {"label": "支付金额", "field": S("payment_amount")},
            {"label": "支付笔数", "field": S("payment_count")},
            {"label": "平均单笔支付", "field": U("平均单笔支付")},
            {"label": "支付方式数", "field": C("payment_type")},
        ],
        "pills": [("支付方式 · ", "金额"), ("月度 · ", "支付金额"), ("支付方式 · ", "笔数")],
        "sheets": [
            {"name": "支付方式金额", "mark": "Bar", "rows": [D("payment_type")], "cols": [S("payment_amount")],
             "sort": (D("payment_type"), S("payment_amount"), "DESC"),
             "text": S("payment_amount"), "show_labels": True, "hide_axes": ["cols"], "header_width": 115},
            {"name": "月度支付金额", "mark": "Bar", "cols": [D("order_month")], "rows": [S("payment_amount")],
             "hide_axes": ["rows"]},
            {"name": "支付方式笔数", "mark": "Bar", "rows": [D("payment_type")], "cols": [S("payment_count")],
             "sort": (D("payment_type"), S("payment_count"), "DESC"),
             "text": S("payment_count"), "show_labels": True, "hide_axes": ["cols"], "header_width": 115},
        ],
    },
]

# 面向业务使用的工作簿分组。每个分组仍保留原主题数据源和口径，
# 只是把关联度高的仪表板放进同一个 Tableau 工作簿，减少打开入口。
WORKBOOK_GROUPS = [
    ("overview", ["overview"]),
    ("commercial", ["category", "seller"]),
    ("customer", ["user", "payment"]),
    ("fulfillment", ["fulfillment"]),
]


def load_columns(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = list(reader.fieldnames or [])
        sample = [row for _, row in zip(range(3000), reader)]
    columns = []
    for field in fields:
        if field == "order_month_date":
            dtype = "date"
        elif field in TEXT_COLS:
            dtype = "string"
        elif field in NUMERIC_DIM_COLS:
            dtype = "integer"
        else:
            values = [row[field] for row in sample if row[field] not in ("", None)]
            if values and all(re.fullmatch(r"-?\d+", v) for v in values):
                dtype = "integer"
            elif values and all(re.fullmatch(r"-?\d+(\.\d+)?([eE][-+]?\d+)?", v) for v in values):
                dtype = "real"
            else:
                dtype = "string"
        columns.append((field, dtype))
    return columns


def col_def(parent, name, dtype, calc=None):
    attrs = {"datatype": dtype, "name": f"[{name}]"}
    if calc is not None and "default_format" in calc:
        attrs["default-format"] = calc["default_format"]
    if dtype == "string":
        attrs.update({"role": "dimension", "type": "nominal"})
    elif dtype == "date" or name in NUMERIC_DIM_COLS:
        attrs.update({"role": "dimension", "type": "ordinal"})
    else:
        attrs.update({"role": "measure", "type": "quantitative"})
    el = ET.SubElement(parent, "column", attrs)
    if calc is not None:
        ET.SubElement(el, "calculation", {"class": "tableau", "formula": calc["formula"]})
    return el


def instance(name, mode, dtype):
    if mode == "dim":
        if dtype in ("date",) or name in NUMERIC_DIM_COLS:
            return ("None", f"[none:{name}:ok]", "ordinal")
        return ("None", f"[none:{name}:nk]", "nominal")
    if mode == "sum":
        return ("Sum", f"[sum:{name}:qk]", "quantitative")
    if mode == "usr":
        return ("User", f"[usr:{name}:qk]", "quantitative")
    if mode == "ctd":
        return ("CountD", f"[ctd:{name}:qk]", "quantitative")
    if mode == "max":
        return ("Max", f"[max:{name}:qk]", "quantitative")
    raise ValueError(mode)


def add_instance(parent, name, mode, dtype):
    derivation, inst_name, typ = instance(name, mode, dtype)
    ET.SubElement(parent, "column-instance", {
        "column": f"[{name}]", "derivation": derivation, "name": inst_name,
        "pivot": "key", "type": typ,
    })
    return inst_name


def field_ref(ds_name, name, mode, dtype_map):
    _, inst_name, _ = instance(name, mode, dtype_map.get(name, "string"))
    return f"[{ds_name}].{inst_name}"


def build_datasource(parent, theme, rel_dir):
    ds = ET.SubElement(parent, "datasource", {
        "caption": theme["caption"], "inline": "true", "name": theme["ds"], "version": "18.1",
    })
    conn = ET.SubElement(ds, "connection", {"class": "federated"})
    ncs = ET.SubElement(conn, "named-connections")
    ac = ET.SubElement(ncs, "named-connection", {"name": f"{theme['ds']}leaf"})
    ET.SubElement(ac, "connection", {
        "auto-extract": "yes", "character-set": "UTF-8", "class": "textscan",
        "directory": rel_dir, "driver": "", "filename": theme["file"],
        "force-character-set": "no", "force-header": "no", "force-separator": "no",
        "header": "yes", "separator": ",", "text-qualifier": '"',
    })
    table_ref = f"{theme['table']}#csv"
    rel = ET.SubElement(conn, "relation", {
        "connection": f"{theme['ds']}leaf", "name": table_ref,
        "table": f"[{table_ref}]", "type": "table",
    })
    cols_el = ET.SubElement(rel, "columns", {
        "character-set": "UTF-8", "header": "yes", "locale": "en_US",
        "separator": ",", "text-qualifier": '"',
    })
    for idx, (name, dtype) in enumerate(theme["columns"]):
        ET.SubElement(cols_el, "column", {"datatype": dtype, "name": name, "ordinal": str(idx)})
    ET.SubElement(conn, "refresh", {"increment-key": "", "incremental-updates": "false"})
    records = ET.SubElement(conn, "metadata-records")
    for idx, (name, dtype) in enumerate(theme["columns"]):
        rec = ET.SubElement(records, "metadata-record", {"class": "column"})
        remote_type, aggregation = REMOTE[dtype]
        ET.SubElement(rec, "remote-name").text = name
        ET.SubElement(rec, "remote-type").text = str(remote_type)
        ET.SubElement(rec, "local-name").text = f"[{name}]"
        ET.SubElement(rec, "parent-name").text = f"[{table_ref}]"
        ET.SubElement(rec, "remote-alias").text = name
        ET.SubElement(rec, "ordinal").text = str(idx)
        ET.SubElement(rec, "local-type").text = dtype
        ET.SubElement(rec, "aggregation").text = aggregation
        if dtype == "string":
            ET.SubElement(rec, "scale").text = "1"
            ET.SubElement(rec, "width").text = "1073741823"
        ET.SubElement(rec, "contains-null").text = "true"
        if dtype == "string":
            ET.SubElement(rec, "collation", {"flag": "0", "name": "LEN_RUS"})
        attrs = ET.SubElement(rec, "attributes")
        if dtype == "integer":
            a = ET.SubElement(attrs, "attribute", {"datatype": "integer", "name": "DebugRemoteMetadata (size)"})
            a.text = "8"
            a = ET.SubElement(attrs, "attribute", {"datatype": "string", "name": "DebugRemoteType"})
            a.text = '"sint64"'
        elif dtype == "real":
            a = ET.SubElement(attrs, "attribute", {"datatype": "integer", "name": "DebugRemoteMetadata (size)"})
            a.text = "8"
            a = ET.SubElement(attrs, "attribute", {"datatype": "string", "name": "DebugRemoteType"})
            a.text = '"double"'
        elif dtype == "string":
            a = ET.SubElement(attrs, "attribute", {"datatype": "string", "name": "DebugRemoteCollation"})
            a.text = '"en_US"'
            a = ET.SubElement(attrs, "attribute", {"datatype": "string", "name": "DebugRemoteMetadata (compression)"})
            a.text = '"heap"'
            a = ET.SubElement(attrs, "attribute", {"datatype": "integer", "name": "DebugRemoteMetadata (size)"})
            a.text = "4294967292"
            a = ET.SubElement(attrs, "attribute", {"datatype": "integer", "name": "DebugRemoteMetadata (storagewidth)"})
            a.text = "8"
            a = ET.SubElement(attrs, "attribute", {"datatype": "string", "name": "DebugRemoteType"})
            a.text = '"str"'
        else:  # date
            a = ET.SubElement(attrs, "attribute", {"datatype": "string", "name": "DebugRemoteType"})
            a.text = '"DATE"'
    cap = ET.SubElement(records, "metadata-record", {"class": "capability"})
    ET.SubElement(cap, "remote-name")
    ET.SubElement(cap, "remote-type").text = "0"
    ET.SubElement(cap, "parent-name").text = f"[{table_ref}]"
    ET.SubElement(cap, "remote-alias")
    ET.SubElement(cap, "aggregation").text = "Count"
    ET.SubElement(cap, "contains-null").text = "true"
    attrs = ET.SubElement(cap, "attributes")
    for key, value in (
        ("character-set", '"UTF-8"'), ("collation", '"en_US"'), ("field-delimiter", '","'),
        ("header-row", '"true"'), ("locale", '"en_US"'), ("quote-char", '"\\""'), ("single-char", '""'),
    ):
        ET.SubElement(attrs, "attribute", {"datatype": "string", "name": key}).text = value
    ET.SubElement(ds, "aliases", {"enabled": "yes"})
    for name, dtype in theme["columns"]:
        col_def(ds, name, dtype)
    for calc in theme.get("calcs", []):
        col_def(ds, calc["name"], calc["dtype"], calc)
    ET.SubElement(ds, "layout", {
        "dim-ordering": "alphabetic", "dim-percentage": "0.5",
        "measure-ordering": "alphabetic", "measure-percentage": "0.4", "show-structure": "true",
    })
    return ds


def used_fields(spec):
    fields = list(spec.get("rows", [])) + list(spec.get("cols", []))
    for key in ("text", "color", "size"):
        if spec.get(key):
            fields.append(spec[key])
    if spec.get("top_n"):
        dim_f, measure_f, _ = spec["top_n"]
        fields.extend([dim_f, measure_f])
    if spec.get("sort"):
        dim_f, measure_f, _ = spec["sort"]
        fields.extend([dim_f, measure_f])
    seen = []
    for field in fields:
        if field not in seen:
            seen.append(field)
    return seen


def shelf(theme, ds_name, fields, dtype_map):
    refs = []
    for name, mode in fields:
        _, inst_name, _ = instance(name, mode, dtype_map.get(name, "string"))
        refs.append(f"[{ds_name}].{inst_name}")
    if not refs:
        return ""
    return refs[0] if len(refs) == 1 else "(" + " / ".join(refs) + ")"


def add_format(parent, attr, value, **extra):
    attrs = {"attr": attr, "value": value}
    attrs.update(extra)
    return ET.SubElement(parent, "format", attrs)


def build_style(table, spec, ds_name=None, dtype_map=None):
    style = ET.SubElement(table, "style")
    rule = ET.SubElement(style, "style-rule", {"element": "worksheet"})
    add_format(rule, "font-family", FONT)
    add_format(rule, "font-size", "9")
    add_format(rule, "display-field-labels", "false", scope="cols")
    add_format(rule, "display-field-labels", "false", scope="rows")
    rule = ET.SubElement(style, "style-rule", {"element": "label"})
    add_format(rule, "font-family", FONT)
    add_format(rule, "font-size", "9")
    add_format(rule, "color", TEXT_DARK)
    if spec.get("rotate_cols") and spec.get("cols") and ds_name is not None and dtype_map is not None:
        name, mode = spec["cols"][0]
        ref = field_ref(ds_name, name, mode, dtype_map)
        add_format(rule, "text-orientation", "-90", field=ref)
    rule = ET.SubElement(style, "style-rule", {"element": "header"})
    add_format(rule, "band-color", CARD)
    add_format(rule, "border-style", "none", scope="rows")
    add_format(rule, "border-style", "none", scope="cols")
    add_format(rule, "border-width", "0", scope="rows")
    add_format(rule, "border-width", "0", scope="cols")
    if spec.get("header_width") and spec.get("rows") and ds_name is not None and dtype_map is not None:
        name, mode = spec["rows"][0]
        ref = field_ref(ds_name, name, mode, dtype_map)
        add_format(rule, "width", str(spec["header_width"]), field=ref)
    rule = ET.SubElement(style, "style-rule", {"element": "table-div"})
    add_format(rule, "line-visibility", "off", scope="cols")
    add_format(rule, "line-visibility", "off", scope="rows")
    rule = ET.SubElement(style, "style-rule", {"element": "header-div"})
    add_format(rule, "line-visibility", "off", scope="cols")
    add_format(rule, "line-visibility", "off", scope="rows")
    for element in ("gridline", "zeroline"):
        rule = ET.SubElement(style, "style-rule", {"element": element})
        add_format(rule, "line-visibility", "off", scope="cols")
        add_format(rule, "line-visibility", "off", scope="rows")
    rule = ET.SubElement(style, "style-rule", {"element": "axis"})
    hide_axes = set(spec.get("hide_axes", []))
    for scope, fields in (("cols", spec.get("cols", [])), ("rows", spec.get("rows", []))):
        add_format(rule, "line-visibility", "off", scope=scope)
        if scope in hide_axes:
            add_format(rule, "display", "false", scope=scope)
        if fields and ds_name is not None and dtype_map is not None:
            name, mode = fields[0]
            ref = field_ref(ds_name, name, mode, dtype_map)
            add_format(rule, "title", "", **{"class": "0", "field": ref, "scope": scope})
    rule = ET.SubElement(style, "style-rule", {"element": "mark"})
    add_format(rule, "mark-color", spec.get("mark_color", TEAL))
    add_format(rule, "mark-transparency", "255")
    add_format(rule, "has-stroke", "false")
    if spec.get("kpi"):
        rule = ET.SubElement(style, "style-rule", {"element": "cell"})
        add_format(rule, "text-align", "center")
        add_format(rule, "font-family", FONT)
        add_format(rule, "font-size", "18")
        add_format(rule, "font-weight", "bold")
        add_format(rule, "color", TEXT_DARK)
        rule = ET.SubElement(style, "style-rule", {"element": "label"})
        add_format(rule, "text-align", "center")
        add_format(rule, "font-family", FONT)
        add_format(rule, "font-size", "18")
        add_format(rule, "color", TEXT_DARK)
    return style


def build_worksheet(parent, theme, spec, ds_name, dtype_map):
    ws = ET.SubElement(parent, "worksheet", {"name": spec["name"]})
    table = ET.SubElement(ws, "table")
    view = ET.SubElement(table, "view")
    dss = ET.SubElement(view, "datasources")
    ET.SubElement(dss, "datasource", {"caption": theme["caption"], "name": ds_name})
    deps = ET.SubElement(view, "datasource-dependencies", {"datasource": ds_name})
    for name, dtype in theme["columns"]:
        col_def(deps, name, dtype)
    for calc in theme.get("calcs", []):
        col_def(deps, calc["name"], calc["dtype"], calc)
    used = used_fields(spec)
    for name, mode in used:
        add_instance(deps, name, mode, dtype_map.get(name, "real"))
    if spec.get("top_n"):
        dim_f, measure_f, count = spec["top_n"]
        _, dim_inst, _ = instance(dim_f[0], dim_f[1], dtype_map.get(dim_f[0], "string"))
        flt = ET.SubElement(view, "filter", {
            "class": "categorical", "column": f"[{ds_name}].{dim_inst}",
        })
        top = ET.SubElement(flt, "groupfilter", {
            "count": str(count), "end": "top", "function": "end", "units": "records",
            f"{{{NS_UI}}}ui-marker": "end", f"{{{NS_UI}}}ui-top-by-field": "true",
        })
        order = ET.SubElement(top, "groupfilter", {
            "direction": "DESC", "expression": f"SUM([{measure_f[0]}])", "function": "order",
            f"{{{NS_UI}}}ui-marker": "order",
        })
        ET.SubElement(order, "groupfilter", {
            "function": "level-members", "level": dim_inst,
            f"{{{NS_UI}}}ui-enumeration": "all", f"{{{NS_UI}}}ui-marker": "enumerate",
        })
    if spec.get("sort"):
        dim_f, measure_f, direction = spec["sort"]
        _, dim_inst, _ = instance(dim_f[0], dim_f[1], dtype_map.get(dim_f[0], "string"))
        _, measure_inst, _ = instance(measure_f[0], measure_f[1], dtype_map.get(measure_f[0], "real"))
        ET.SubElement(view, "sort", {
            "class": "computed", "column": f"[{ds_name}].{dim_inst}",
            "direction": direction, "using": f"[{ds_name}].{measure_inst}",
        })
    slices = ET.SubElement(view, "slices")
    for name, mode in used:
        _, inst_name, _ = instance(name, mode, dtype_map.get(name, "string"))
        ET.SubElement(slices, "column").text = f"[{ds_name}].{inst_name}"
    ET.SubElement(view, "aggregation", {"value": "true"})
    build_style(table, spec, ds_name, dtype_map)
    panes = ET.SubElement(table, "panes")
    pane = ET.SubElement(panes, "pane")
    pview = ET.SubElement(pane, "view")
    ET.SubElement(pview, "breakdown", {"value": "auto"})
    ET.SubElement(pane, "mark", {"class": spec.get("mark", "Automatic")})
    encodings = ET.SubElement(pane, "encodings")
    if spec.get("color"):
        encodings.append(ET.Element("color", {"column": field_ref(ds_name, *spec["color"], dtype_map)}))
    if spec.get("size"):
        encodings.append(ET.Element("size", {"column": field_ref(ds_name, *spec["size"], dtype_map)}))
    if spec.get("text"):
        encodings.append(ET.Element("text", {"column": field_ref(ds_name, *spec["text"], dtype_map)}))
    if not spec.get("kpi"):
        tooltip = ET.SubElement(pane, "customized-tooltip", {"show-buttons": "false"})
        ET.SubElement(tooltip, "formatted-text")
    pstyle = ET.SubElement(pane, "style")
    mrule = ET.SubElement(pstyle, "style-rule", {"element": "mark"})
    if spec.get("show_labels") or spec.get("kpi"):
        add_format(mrule, "mark-labels-show", "true")
        add_format(mrule, "mark-labels-cull", "true")
    else:
        add_format(mrule, "mark-labels-show", "false")
    ET.SubElement(table, "rows").text = shelf(theme, ds_name, spec.get("rows", []), dtype_map)
    ET.SubElement(table, "cols").text = shelf(theme, ds_name, spec.get("cols", []), dtype_map)
    return ws


def px(x, y, w, h):
    """Convert 1000x900 poster pixel geometry to Tableau zone coordinates."""
    return {
        "x": str(round(x / 1000 * 100000)),
        "y": str(round(y / 900 * 100000)),
        "w": str(round(w / 1000 * 100000)),
        "h": str(round(h / 900 * 100000)),
    }


def zone_style(zone, bg=None, border=None, padding=None, margin=None):
    zs = ET.SubElement(zone, "zone-style")
    if border is not None:
        add_format(zs, "border-color", border)
        add_format(zs, "border-style", "solid")
        add_format(zs, "border-width", "1")
    if bg is not None:
        add_format(zs, "background-color", bg)
    if margin is not None:
        add_format(zs, "margin", margin)
    if padding is not None:
        add_format(zs, "padding", padding)
    return zs


def text_zone(parent, zid, x, y, w, h, runs, bg=None, border=None, padding="0", margin="0"):
    zone = ET.SubElement(parent, "zone", {"type": "text", "id": str(zid), **px(x, y, w, h)})
    ft = ET.SubElement(zone, "formatted-text")
    for text, attrs in runs:
        run = ET.SubElement(ft, "run", attrs)
        run.text = text
    zone_style(zone, bg=bg, border=border, padding=padding, margin=margin)
    return zone


def sheet_zone(parent, zid, name, x, y, w, h):
    zone = ET.SubElement(parent, "zone", {
        "name": name, "show-title": "false", "id": str(zid), **px(x, y, w, h),
    })
    zone_style(zone, bg=CARD, padding="6", margin="0")
    return zone


def run_style(size, color, bold=False, center=True):
    attrs = {"fontname": FONT, "fontsize": str(size), "fontcolor": color}
    if bold:
        attrs["bold"] = "true"
    if center:
        attrs["fontalignment"] = "1"
    return attrs


def build_dashboard(parent, theme):
    db = ET.SubElement(parent, "dashboard", {"name": theme["dashboard"]})
    ET.SubElement(db, "size", {
        "maxheight": "900", "maxwidth": "1000", "minheight": "900", "minwidth": "1000",
    })
    dss = ET.SubElement(db, "datasources")
    ET.SubElement(dss, "datasource", {"caption": theme["caption"], "name": theme["ds"]})
    zones = ET.SubElement(db, "zones")
    root_zone = ET.SubElement(zones, "zone", {
        "h": "100000", "id": "1", "type": "layout-basic", "w": "100000", "x": "0", "y": "0",
    })

    text_zone(root_zone, 2, 0, 0, 1000, 42,
              [(f"Olist 电商数仓 · {theme['dashboard']}", run_style(20, "#FFFFFF", bold=True))],
              bg=TEAL, padding="6")
    text_zone(root_zone, 3, 0, 34, 1000, 28,
              [("Brazil Olist Marketplace  ·  ADS 主题表直连  ·  2017-03 – 2018-08  ·  Tableau 2026.3",
                run_style(9, "#E4F5F7"))],
              bg=TEAL, padding="0")
    text_zone(root_zone, 4, 10, 70, 980, 24,
              [("2017-03 – 2018-08   ·   20 个自然月   ·   ADS 直连",
                run_style(8, TEAL_DARK, bold=True))],
              bg=TEAL_SOFT, padding="4")

    kpi_names = [s["name"] for s in theme["kpi_sheets"]]
    for idx, name in enumerate(kpi_names):
        sheet_zone(root_zone, 5 + idx, name, 10 + idx * 247, 100, 239, 76)
    for idx, kpi in enumerate(theme["kpis"]):
        text_zone(root_zone, 20 + idx, 16 + idx * 247, 104, 227, 20,
                  [(kpi["label"], run_style(8, TEXT_MUTED))],
                  bg=CARD, padding="2")

    chart_sheets = [s for s in theme["sheets"] if not s.get("kpi")]
    pills = theme["pills"]
    # row 1: two charts + pills
    for idx in range(2):
        prefix, accent = pills[idx]
        text_zone(root_zone, 9 + idx, 10 + idx * 495, 184, 485, 24,
                  [(prefix, run_style(10, TEXT_DARK, bold=True)),
                   (accent, run_style(10, TEAL_DARK, bold=True))],
                  bg=TEAL_SOFT, padding="3")
        sheet_zone(root_zone, 11 + idx, chart_sheets[idx]["name"], 10 + idx * 495, 212, 485, 278)
    # row 2: one full-width chart + pill
    prefix, accent = pills[2]
    text_zone(root_zone, 13, 10, 496, 980, 24,
              [(prefix, run_style(10, TEXT_DARK, bold=True)),
               (accent, run_style(10, TEAL_DARK, bold=True))],
              bg=TEAL_SOFT, padding="3")
    sheet_zone(root_zone, 14, chart_sheets[2]["name"], 10, 524, 980, 314)

    text_zone(root_zone, 15, 10, 844, 980, 20,
              [(theme["note"], run_style(8, TEXT_MUTED))],
              bg=BG, padding="0")
    text_zone(root_zone, 16, 10, 866, 980, 16,
              [(f"Data Source: data/tableau/{theme['file']}   ·   Tableau 2026.3   ·   Olist E-Commerce Data Warehouse",
                run_style(7, "#7C8E95"))],
              bg=BG, padding="0")
    zone_style(root_zone, bg=BG, padding="0", margin="0")
    return db


def build_windows(parent, theme, dtype_map):
    for sheet in theme["sheets"]:
        name = sheet["name"]
        win = ET.SubElement(parent, "window", {"class": "worksheet", "name": name})
        cards = ET.SubElement(win, "cards")
        left = ET.SubElement(cards, "edge", {"name": "left"})
        strip = ET.SubElement(left, "strip", {"size": "195"})
        ET.SubElement(strip, "card", {"type": "pages"})
        ET.SubElement(strip, "card", {"type": "filters"})
        ET.SubElement(strip, "card", {"type": "marks"})
        top = ET.SubElement(cards, "edge", {"name": "top"})
        for ctype in ("columns", "rows", "title"):
            strip = ET.SubElement(top, "strip", {"size": "2147483647"})
            ET.SubElement(strip, "card", {"type": ctype})
        viewpoint = ET.SubElement(win, "viewpoint")
        ET.SubElement(viewpoint, "zoom", {"type": "entire-view"})
        dims = [f for f in used_fields(sheet) if f[1] == "dim"]
        if dims:
            hl = ET.SubElement(viewpoint, "highlight")
            cow = ET.SubElement(hl, "color-one-way")
            for name_d, mode in dims:
                _, inst_name, _ = instance(name_d, mode, dtype_map.get(name_d, "string"))
                ET.SubElement(cow, "field").text = f"[{theme['ds']}].{inst_name}"
    return


def build_dashboard_window(parent, theme, maximized=False):
    attrs = {"class": "dashboard", "name": theme["dashboard"]}
    if maximized:
        attrs["maximized"] = "true"
    win = ET.SubElement(parent, "window", attrs)
    vps = ET.SubElement(win, "viewpoints")
    for sheet in theme["sheets"]:
        vp = ET.SubElement(vps, "viewpoint", {"name": sheet["name"]})
        ET.SubElement(vp, "zoom", {"type": "entire-view"})
    ET.SubElement(win, "active", {"id": "-1"})
    return win


def indent(elem, level=0):
    i = "\n" + level * "  "
    if len(elem):
        if not elem.text or not elem.text.strip():
            elem.text = i + "  "
        for child in elem:
            indent(child, level + 1)
        if not elem[-1].tail or not elem[-1].tail.strip():
            elem[-1].tail = i
    if level and (not elem.tail or not elem.tail.strip()):
        elem.tail = i


def prepare_theme(theme):
    path = DATA_DIR / theme["file"]
    if not path.exists():
        raise FileNotFoundError(path)
    theme = dict(theme)
    theme["columns"] = load_columns(path)
    theme["chart_sheets"] = list(theme["sheets"])
    kpi_sheets = []
    for kpi in theme.get("kpis", []):
        kpi_sheets.append({
            "name": f"{theme['dashboard']}-KPI-{kpi['label']}",
            "mark": "Text",
            "rows": [],
            "cols": [],
            "text": kpi["field"],
            "kpi": kpi,
            "hide_axes": ["cols", "rows"],
        })
    theme["kpi_sheets"] = kpi_sheets
    theme["sheets"] = kpi_sheets + theme["chart_sheets"]
    return theme


def build_workbook(themes, rel_dir):
    root = ET.Element("workbook", {
        "locale": "en_US", "source-build": "0.0.0 (0000.0.0.0)",
        "source-platform": "win", "version": "18.1",
    })
    prefs = ET.SubElement(root, "preferences")
    ET.SubElement(prefs, "preference", {"name": "ui.encoding.shelf.height", "value": "24"})
    ET.SubElement(prefs, "preference", {"name": "ui.shelf.height", "value": "26"})
    ET.SubElement(root, "style-theme", {"name": "smooth"})
    dss = ET.SubElement(root, "datasources")
    ET.SubElement(root, "actions")
    worksheets = ET.SubElement(root, "worksheets")
    dashboards = ET.SubElement(root, "dashboards")
    windows = ET.SubElement(root, "windows", {"source-height": "32"})
    for idx, theme in enumerate(themes):
        dtype_map = {name: dtype for name, dtype in theme["columns"]}
        dtype_map.update({c["name"]: c["dtype"] for c in theme.get("calcs", [])})
        build_datasource(dss, theme, rel_dir)
        for spec in theme["sheets"]:
            build_worksheet(worksheets, theme, spec, theme["ds"], dtype_map)
        build_dashboard(dashboards, theme)
        build_dashboard_window(windows, theme, maximized=(idx == 0))
        build_windows(windows, theme, dtype_map)
    return root


def write_workbook(root, path):
    indent(root)
    tree = ET.ElementTree(root)
    with path.open("wb") as handle:
        tree.write(handle, encoding="utf-8", xml_declaration=True)
    return path


def main():
    themes = [prepare_theme(t) for t in THEMES]
    by_slug = {theme["slug"]: theme for theme in themes}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob("Olist-Commerce-DW_*.twb"):
        old.unlink()
    manifest = []
    for group_slug, theme_slugs in WORKBOOK_GROUPS:
        group_themes = [by_slug[slug] for slug in theme_slugs]
        root = build_workbook(group_themes, "../../../data/tableau")
        out = OUT_DIR / f"Olist-Commerce-DW_{group_slug}.twb"
        write_workbook(root, out)
        rows = 0
        files = []
        sheets = []
        for theme in group_themes:
            with (DATA_DIR / theme["file"]).open(encoding="utf-8-sig", newline="") as handle:
                rows += sum(1 for _ in csv.DictReader(handle))
            files.append(theme["file"])
            sheets.extend(s["name"] for s in theme["sheets"])
        manifest.append((
            group_slug, out.name, " / ".join(t["dashboard"] for t in group_themes),
            " / ".join(t["ds"] for t in group_themes), " / ".join(files),
            rows, ";".join(sheets),
        ))
        print(f"wrote {out.name}: themes={','.join(theme_slugs)} rows={rows} sheets={len(sheets)}")
    with (OUT_DIR / "manifest.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["slug", "workbook", "dashboard", "datasource", "csv", "rows", "worksheets"])
        writer.writerows(manifest)


if __name__ == "__main__":
    main()
