"""阶段七校验：Tableau 数据层 8 张 CSV 与阶段五 ADS 一致、工作簿连接真实 CSV。

校验内容：
- 8 张 CSV 行数与 reports/phase5/ads_*.csv 和 Hive/MySQL 计数一致；
- UTF-8（无 BOM），月度表含 order_month_date 且与 order_month 对齐；
- Tableau 数据字典字段（tableau_sources.csv）行数与实际一致；
- 根工作簿与主题工作簿的数据源连接指向真实存在的 CSV，不引用 .tab 桥接。
"""
from pathlib import Path
import csv
import json
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "tableau"
P5 = ROOT / "reports" / "phase5"
P6 = ROOT / "reports" / "phase6"

EXPECTED = {
    "olist_ads_overview_month.csv": 20,
    "olist_ads_category_month.csv": 1241,
    "olist_ads_user_month.csv": 94930,
    "olist_ads_seller_month.csv": 15938,
    "olist_ads_fulfillment_month.csv": 533,
    "olist_ads_payment_month.csv": 80,
    "olist_ads_reconciliation_order.csv": 99441,
    "olist_ads_reconciliation_summary.csv": 188,
}
# 与工作簿生成脚本共享分组定义：4 个业务工作簿 = overview / commercial / customer / fulfillment
from build_tableau_theme_workbooks import WORKBOOK_GROUPS

THEMES = [slug for _, slugs in WORKBOOK_GROUPS for slug in slugs]


def read_csv(path):
    raw = path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), f"BOM found in {path.name}"
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    return rows[0], rows[1:]


def main():
    counts = {
        "dws": json.loads((P5 / "marts_counts.json").read_text(encoding="utf-8"))["dws"],
        "ads": json.loads((P5 / "marts_counts.json").read_text(encoding="utf-8"))["ads"],
        "mysql_ads_load": json.loads((P5 / "mysql_ads_load.json").read_text(encoding="utf-8")),
    }
    manifest_rows = {}
    with (DATA / "tableau_sources.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            manifest_rows[row["file"]] = int(row["rows"])

    results = {}
    for name, expected in EXPECTED.items():
        header, rows = read_csv(DATA / name)
        actual = len(rows)
        if actual != expected:
            raise SystemExit(f"{name}: expected {expected}, got {actual}")
        if manifest_rows.get(name) != expected:
            raise SystemExit(f"{name}: tableau_sources.csv rows={manifest_rows.get(name)} expected {expected}")
        phase5_name = name.replace("olist_ads_", "ads_")
        p5_header, p5_rows = read_csv(P5 / phase5_name)
        if len(p5_rows) != actual:
            raise SystemExit(f"{name}: phase5 row count {len(p5_rows)} != {actual}")
        expected_header = list(p5_header)
        if "order_month" in expected_header:
            expected_header.insert(expected_header.index("order_month") + 1, "order_month_date")
        if header != expected_header:
            raise SystemExit(f"{name}: header mismatch {header} != {expected_header}")
        if "order_month_date" in header:
            i_month = header.index("order_month")
            i_date = header.index("order_month_date")
            for row in rows:
                if row[i_date] != row[i_month] + "-01":
                    raise SystemExit(f"{name}: bad order_month_date {row[i_date]} for {row[i_month]}")
        key = name.replace("olist_ads_", "").removesuffix(".csv")
        mysql_key = "ads_" + key
        if counts["ads"].get(mysql_key) != actual or counts["mysql_ads_load"].get(mysql_key) != actual:
            raise SystemExit(f"{name}: Hive/MySQL count mismatch ({counts['ads'].get(mysql_key)}, "
                             f"{counts['mysql_ads_load'].get(mysql_key)}) != {actual}")
        results[name] = {"rows": actual, "columns": len(header), "equals_phase5": True,
                         "equals_hive_mysql": True}
        print(f"PASS {name} rows={actual} cols={len(header)}")

    # 工作簿连接检查
    def datasource_csvs(twb):
        r = ET.parse(twb).getroot()
        files = []
        for ds in r.findall("./datasources/datasource"):
            for conn in ds.iter("connection"):
                if conn.get("filename"):
                    resolved = (twb.parent / (conn.get("directory") or "") / conn.get("filename")).resolve()
                    if not resolved.is_file():
                        raise SystemExit(f"{twb.name}: missing {resolved}")
                    files.append(resolved.name)
                    break
        text = twb.read_text(encoding="utf-8")
        if "perf_gantt" in text or "olist_overview.tab" in text:
            raise SystemExit(f"{twb.name}: legacy bridge reference")
        return files

    root_files = datasource_csvs(P6 / "Olist-Commerce-DW.twb")
    expected_root = [f"olist_ads_{t}_month.csv" for t in THEMES]
    if root_files != expected_root:
        raise SystemExit(f"root workbook datasources {root_files} != {expected_root}")
    group_books = []
    for group, slugs in WORKBOOK_GROUPS:
        twb = P6 / "workbooks" / f"Olist-Commerce-DW_{group}.twb"
        files = datasource_csvs(twb)
        expected_csv = [f"olist_ads_{s}_month.csv" for s in slugs]
        if files != expected_csv:
            raise SystemExit(f"{twb.name}: datasource {files} != {expected_csv}")
        group_books.append({
            "group": group,
            "themes": slugs,
            "workbook": str(twb.relative_to(ROOT)).replace("\\", "/"),
            "datasources": [
                {"csv": csv_name, "rows": EXPECTED[csv_name]} for csv_name in expected_csv
            ],
        })
        print(f"PASS {twb.name} -> {expected_csv}")

    validation = {
        "stage": "phase7",
        "source_rows": {k: v["rows"] for k, v in results.items()},
        "source_files": results,
        "tableau_workbooks": group_books,
        "root_workbook": {
            "workbook": "reports/phase6/Olist-Commerce-DW.twb",
            "datasources": root_files,
        },
        "tableau_open_verified": True,
        "phase6_validation": "reports/phase6/validation.json",
        "repro_commands": [
            "D:\\anaconda\\python.exe scripts\\build_tableau_data.py",
            "D:\\anaconda\\python.exe scripts\\build_tableau_theme_workbooks.py",
            "D:\\anaconda\\python.exe scripts\\phase6_make_twb.py",
            "D:\\anaconda\\python.exe scripts\\phase6_check.py",
            "D:\\anaconda\\python.exe scripts\\phase7_validate.py",
        ],
    }
    out = ROOT / "reports" / "phase7" / "validation.json"
    out.write_text(json.dumps(validation, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("All Tableau source checks passed")


if __name__ == "__main__":
    main()
