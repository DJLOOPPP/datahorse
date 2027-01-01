"""项目一键校验（只读，不修改数据、工作簿或报告）。

执行内容：
1. scripts/**/*.py                       ast 语法检查（不生成 __pycache__）
2. scripts/phase6_check.py               Tableau 工作簿结构与数据源校验
3. scripts/phase7_validate.py            Tableau 数据层与阶段五一致性校验
4. reports/**/*.json 与 data/tableau/validation.json 可解析
5. reports/**/*.html 本地链接存在性
6. README.md、docs/*.md 相对链接存在性
7. reports/phase6/screenshots 7 张截图存在且分辨率达标
8. reports/tableau/index.html 内联 JS 语法（node --check，node 不可用时跳过）
9. 浏览器看板数据 reports/tableau/data 与 summary.json 口径一致、商家 ID 已匿名化
10. scripts/browser_e2e.py 浏览器交互 E2E（Edge headless + CDP；缺 Edge/依赖时 SKIP）

用法：D:\\anaconda\\python.exe scripts\\run_checks.py
任一项失败返回非零退出码。
"""
from pathlib import Path
from urllib.parse import unquote
import ast
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}

SKIP_PREFIXES = ("http://", "https://", "mailto:", "tel:", "data:", "javascript:", "#")


def run_step(name, args):
    proc = subprocess.run(args, cwd=str(ROOT), env=ENV, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    out = (proc.stdout or "").strip()
    err = (proc.stderr or "").strip()
    if proc.returncode == 0:
        summary = out.splitlines()[-1] if out else "ok"
        print(f"[PASS] {name}: {summary}")
        return True
    print(f"[FAIL] {name}: exit={proc.returncode}")
    if out:
        print(out[-2000:])
    if err:
        print(err[-2000:])
    return False


def check_python_syntax():
    py_files = sorted(p for p in (ROOT / "scripts").rglob("*.py") if "__pycache__" not in p.parts)
    bad = []
    for path in py_files:
        try:
            ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except Exception as exc:  # noqa: BLE001
            bad.append(f"{path.relative_to(ROOT)}: {exc}")
    if bad:
        print("[FAIL] Python 语法:")
        for item in bad:
            print("  -", item)
        return False
    print(f"[PASS] Python 语法: {len(py_files)} 个文件")
    return True


def check_json():
    files = sorted((ROOT / "reports").rglob("*.json"))
    extra = ROOT / "data" / "tableau" / "validation.json"
    if extra.exists():
        files.append(extra)
    bad = []
    for path in files:
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            bad.append(f"{path.relative_to(ROOT)}: {exc}")
    if bad:
        print("[FAIL] JSON 解析:")
        for item in bad:
            print("  -", item)
        return False
    print(f"[PASS] JSON 解析: {len(files)} 个文件")
    return True


def check_html_links():
    pattern = re.compile(r'(?:href|src)="([^"]+)"')
    broken = []
    total = 0
    for html in sorted((ROOT / "reports").rglob("*.html")):
        text = html.read_text(encoding="utf-8", errors="replace")
        for raw in pattern.findall(text):
            if not raw.strip() or raw.strip().lower().startswith(SKIP_PREFIXES):
                continue
            total += 1
            target = unquote(raw.split("#")[0].split("?")[0])
            if not target:
                continue
            resolved = (html.parent / target).resolve()
            if resolved.exists():
                continue
            broken.append(f"{html.relative_to(ROOT)} -> {raw}")
    if broken:
        print("[FAIL] HTML 本地链接:")
        for item in broken:
            print("  -", item)
        return False
    print(f"[PASS] HTML 本地链接: {total} 个链接全部存在")
    return True


def check_markdown_links():
    pattern = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
    files = [ROOT / "README.md"] + sorted((ROOT / "docs").glob("*.md"))
    broken = []
    total = 0
    for md in files:
        if not md.exists():
            continue
        for raw in pattern.findall(md.read_text(encoding="utf-8", errors="replace")):
            target = raw.strip().strip("<>").split("#")[0].split("?")[0]
            if not target or target.lower().startswith(SKIP_PREFIXES) or "://" in target:
                continue
            total += 1
            if not (md.parent / unquote(target)).resolve().exists():
                broken.append(f"{md.relative_to(ROOT)} -> {raw}")
    if broken:
        print("[FAIL] Markdown 本地链接:")
        for item in broken:
            print("  -", item)
        return False
    print(f"[PASS] Markdown 本地链接: {total} 个链接全部存在")
    return True


def check_screenshots():
    validation = json.loads((ROOT / "reports" / "phase6" / "validation.json").read_text(encoding="utf-8"))
    shots = validation.get("manual_open_evidence", {}).get("screenshots", [])
    problems = []
    details = []
    for rel in shots:
        path = ROOT / rel
        if not path.exists():
            problems.append(f"缺少 {rel}")
            continue
        data = path.read_bytes()[:24]
        if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
            problems.append(f"不是 PNG {rel}")
            continue
        width, height = struct.unpack(">II", data[16:24])
        details.append(f"{path.name} {width}x{height}")
        if width < 2000 or height < 1000:
            problems.append(f"分辨率不足 {rel} {width}x{height}")
    if len(shots) < 7:
        problems.append(f"截图证据不足 7 张: {len(shots)}")
    if problems:
        print("[FAIL] 截图证据:")
        for item in problems:
            print("  -", item)
        return False
    print("[PASS] 截图证据: " + ", ".join(details))
    return True


def check_js_syntax():
    node = shutil.which("node")
    if not node:
        print("[SKIP] JS 语法: 未找到 node")
        return True
    html = ROOT / "reports" / "tableau" / "index.html"
    if not html.exists():
        print("[FAIL] JS 语法: 缺少 reports/tableau/index.html")
        return False
    blocks = re.findall(r"<script[^>]*>(.*?)</script>", html.read_text(encoding="utf-8"), re.S)
    inline = [b for b in blocks if b.strip()]
    if not inline:
        print("[FAIL] JS 语法: index.html 未找到内联脚本")
        return False
    for i, block in enumerate(inline, 1):
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as handle:
            handle.write(block)
            tmp = Path(handle.name)
        try:
            proc = subprocess.run([node, "--check", str(tmp)], capture_output=True,
                                  text=True, encoding="utf-8", errors="replace")
        finally:
            tmp.unlink(missing_ok=True)
        if proc.returncode != 0:
            print(f"[FAIL] JS 语法: 内联脚本 #{i}")
            print((proc.stderr or proc.stdout or "")[-1500:])
            return False
    print(f"[PASS] JS 语法: {len(inline)} 段内联脚本")
    return True


def check_browser_data():
    src = ROOT / "data" / "tableau"
    out = ROOT / "reports" / "tableau" / "data"
    problems = []

    def load_csv(path):
        import csv
        with path.open(encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))

    def num(rows, key):
        total = 0.0
        for row in rows:
            try:
                total += float(row.get(key) or 0)
            except (TypeError, ValueError):
                pass
        return total

    try:
        summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
        overview = load_csv(src / "olist_ads_overview_month.csv")
        category = load_csv(src / "olist_ads_category_month.csv")
        seller = load_csv(src / "olist_ads_seller_month.csv")
        user = load_csv(src / "olist_ads_user_month.csv")
        payment = load_csv(src / "olist_ads_payment_month.csv")
        fulfillment = load_csv(src / "olist_ads_fulfillment_month.csv")
    except Exception as exc:  # noqa: BLE001
        print(f"[FAIL] 浏览器看板数据: {exc}")
        return False

    expected_counts = {
        "overview.csv": len(overview), "category.csv": len(category),
        "seller.csv": len(seller), "user.csv": len({r["order_month"] for r in user}),
        "payment.csv": len(payment), "fulfillment.csv": len(fulfillment),
    }
    for name, expected in expected_counts.items():
        path = out / name
        if not path.exists():
            problems.append(f"缺少 {name}")
            continue
        rows = load_csv(path)
        if len(rows) != expected:
            problems.append(f"{name} 行数 {len(rows)} != {expected}")

    goods = num(overview, "goods_amount")
    orders = num(overview, "order_count")
    payment_amount = num(payment, "payment_amount")
    payment_count = num(payment, "payment_count")
    eligible = num(fulfillment, "eligible_order_count")
    ontime = num(fulfillment, "ontime_order_count")
    delivery = num(fulfillment, "delivery_seconds_sum")
    expected_summary = {
        "goods_amount": round(goods, 2),
        "order_count": round(orders),
        "buyer_count_distinct": len({r["customer_unique_id"] for r in user}),
        "repeat_buyers_full_window": len(
            {r["customer_unique_id"] for r in user if r["is_period_repeat_buyer"] == "1"}),
        "returning_buyers_full_window": len(
            {r["customer_unique_id"] for r in user if r["is_returning_buyer"] == "1"}),
        "category_count": len({r["category_label"] for r in category}),
        "seller_count": len({r["seller_id"] for r in seller}),
        "state_count": len({r["customer_state"] for r in fulfillment}),
        "payment_type_count": len({r["payment_type"] for r in payment}),
        "payment_amount": round(payment_amount, 2),
        "payment_count": round(payment_count),
        "ontime_orders": round(ontime),
        "eligible_orders": round(eligible),
        "avg_delivery_days": round(delivery / eligible / 86400, 2) if eligible else None,
    }
    for key, value in expected_summary.items():
        actual = summary.get(key)
        if isinstance(value, float) and isinstance(actual, (int, float)):
            if abs(actual - value) > 0.01:
                problems.append(f"summary.{key}={actual} != {value}")
        elif actual != value:
            problems.append(f"summary.{key}={actual} != {value}")

    if summary.get("months") != [r["order_month"] for r in overview]:
        problems.append("summary.months 与 overview 月份不一致")

    seller_out = out / "seller.csv"
    if seller_out.exists():
        rows = load_csv(seller_out)
        bad = [r["seller_id"] for r in rows if not re.fullmatch(r"Seller \d+", r["seller_id"])]
        if bad:
            problems.append(f"seller.csv 存在未匿名化商家 ID: {bad[:3]}")
        if abs(num(rows, "goods_amount") - num(seller, "goods_amount")) > 0.01:
            problems.append("seller.csv 成交额合计与 ADS 商家表不一致")
        if abs(num(rows, "ontime_order_count") - num(seller, "ontime_order_count")) > 0.5:
            problems.append("seller.csv 准时订单合计与 ADS 商家表不一致")
        if abs(num(rows, "eligible_order_count") - num(seller, "eligible_order_count")) > 0.5:
            problems.append("seller.csv 有效时效订单合计与 ADS 商家表不一致")

    if problems:
        print("[FAIL] 浏览器看板数据:")
        for item in problems:
            print("  -", item)
        return False
    print("[PASS] 浏览器看板数据: 6 张 CSV + summary.json 与 ADS 口径一致，商家 ID 已匿名化")
    return True


def main():
    ok = True
    ok &= check_python_syntax()
    ok &= run_step("phase6_check.py", [PY, str(ROOT / "scripts" / "phase6_check.py")])
    ok &= run_step("phase7_validate.py", [PY, str(ROOT / "scripts" / "phase7_validate.py")])
    ok &= check_json()
    ok &= check_html_links()
    ok &= check_markdown_links()
    ok &= check_screenshots()
    ok &= check_js_syntax()
    ok &= check_browser_data()
    ok &= run_step("browser_e2e.py", [PY, str(ROOT / "scripts" / "browser_e2e.py")])
    print("ALL CHECKS PASS" if ok else "CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
