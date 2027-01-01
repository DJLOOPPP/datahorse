"""阶段六校验：根工作簿与四个业务工作簿的结构、数据源与实时 CSV 行数。

只验证可自动判定的部分：XML 结构、CSV 相对连接、文件存在性、数据行数、
以及不包含旧版 .tab 桥接文件引用。Tableau 实际打开与渲染由 Tableau 日志
和截图人工留证（见 docs/phase6.md）。
"""
from pathlib import Path
import xml.etree.ElementTree as ET
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_tableau_theme_workbooks import WORKBOOK_GROUPS
P6 = ROOT / "reports" / "phase6"
ROOT_TWB = P6 / "Olist-Commerce-DW.twb"
THEMES = [
    ("overview", "olist_ads_overview_month.csv"),
    ("category", "olist_ads_category_month.csv"),
    ("user", "olist_ads_user_month.csv"),
    ("seller", "olist_ads_seller_month.csv"),
    ("fulfillment", "olist_ads_fulfillment_month.csv"),
    ("payment", "olist_ads_payment_month.csv"),
]


def connection_files(root):
    files = []
    for ds in root.findall("./datasources/datasource"):
        filename = None
        directory = None
        for conn in ds.iter("connection"):
            if conn.get("filename"):
                filename = conn.get("filename")
                directory = conn.get("directory") or ""
                break
        files.append({"directory": directory, "filename": filename})
    return files


def check_csv_connection(base, twb_path, expected_files):
    root = ET.parse(twb_path).getroot()
    connections = connection_files(root)
    assert len(connections) == len(expected_files), (twb_path, connections)
    for conn, expected in zip(connections, expected_files):
        filename = conn["filename"]
        assert filename and filename.endswith(expected), (twb_path, filename)
        resolved = (twb_path.parent / conn["directory"] / filename).resolve()
        assert resolved.is_file(), f"missing CSV for {twb_path.name}: {resolved}"
    text = twb_path.read_text(encoding="utf-8")
    assert "perf_gantt" not in text, f"legacy perf_gantt reference in {twb_path.name}"
    return connections


def main():
    checks = json.loads((ROOT / "reports" / "phase5" / "checks.json").read_text(encoding="utf-8"))

    root_book = ET.parse(ROOT_TWB).getroot()
    worksheets = root_book.findall("./worksheets/worksheet")
    dashboards = root_book.findall("./dashboards/dashboard")
    datasources = root_book.findall("./datasources/datasource")
    assert len(datasources) == 6, len(datasources)
    assert len(worksheets) == 42, len(worksheets)
    assert len(dashboards) == 6, len(dashboards)
    ordered_slugs = [slug for _, slugs in WORKBOOK_GROUPS for slug in slugs]
    root_connections = check_csv_connection(
        P6, ROOT_TWB, [csv for slug in ordered_slugs for theme, csv in THEMES if theme == slug]
    )
    root_files = [c["filename"] for c in root_connections]

    theme_result = []
    for group, slugs in WORKBOOK_GROUPS:
        expected = [(theme, csv_name) for theme, csv_name in THEMES if theme in slugs]
        twb = P6 / "workbooks" / f"Olist-Commerce-DW_{group}.twb"
        r = ET.parse(twb).getroot()
        ws = r.findall("./worksheets/worksheet")
        dash = r.findall("./dashboards/dashboard")
        ds = r.findall("./datasources/datasource")
        assert len(ds) == len(expected) and len(dash) == len(expected), (twb.name, len(ds), len(ws), len(dash))
        files = check_csv_connection(P6 / "workbooks", twb, [csv_name for _, csv_name in expected])
        theme_result.append({
            "group": group,
            "themes": slugs,
            "workbook": f"reports/phase6/workbooks/{twb.name}",
            "datasource_files": [f["filename"] for f in files],
            "worksheets": [w.get("name") for w in ws],
            "dashboards": [d.get("name") for d in dash],
        })

    data_rows = {}
    for _, csv_name in THEMES + [("recon_order", "olist_ads_reconciliation_order.csv"),
                                 ("recon_summary", "olist_ads_reconciliation_summary.csv")]:
        path = ROOT / "data" / "tableau" / csv_name
        with path.open(encoding="utf-8", newline="") as handle:
            data_rows[csv_name] = sum(1 for _ in handle) - 1

    assert checks["overview_goods_cents"] == 1318102713
    assert checks["recon_match"] == 98089
    assert data_rows["olist_ads_overview_month.csv"] == 20

    validation = {
        "workbook": ROOT_TWB.name,
        "tableau_version": "2026.3",
        "structure": {
            "datasources": len(datasources),
            "worksheets": len(worksheets),
            "dashboards": len(dashboards),
        },
        "datasource_files": root_files,
        "theme_workbooks": theme_result,
        "data_rows": data_rows,
        "core_checks": checks,
        "legacy_bridge_files_absent": True,
        "manual_open_evidence": {
            "log": "Tableau 日志 end-workspace.open-workbook rk=ok",
            "workbooks_checked": [group for group, _ in WORKBOOK_GROUPS],
            "root_checked": True,
            "screenshots": [
                "reports/phase6/screenshots/root_dashboard.png",
                "reports/phase6/screenshots/overview_dashboard.png",
                "reports/phase6/screenshots/category_dashboard.png",
                "reports/phase6/screenshots/user_dashboard.png",
                "reports/phase6/screenshots/seller_dashboard.png",
                "reports/phase6/screenshots/fulfillment_dashboard.png",
                "reports/phase6/screenshots/payment_dashboard.png",
            ],
            "note": "打开/渲染为人工实测并用 PrintWindow 截图验证；本脚本只校验结构与数据源。",
        },
    }
    out = P6 / "validation.json"
    out.write_text(json.dumps(validation, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"PASS Tableau workbook XML: root 6 datasources / 42 worksheets / 6 dashboards; "
          f"4 grouped workbooks")


if __name__ == "__main__":
    main()

