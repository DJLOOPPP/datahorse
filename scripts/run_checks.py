"""项目一键校验（只读，不修改数据、工作簿或报告）。

执行内容：
1. scripts/**/*.py                       ast 语法检查（不生成 __pycache__）
2. scripts/phase6_check.py               Tableau 工作簿结构与数据源校验
3. scripts/phase7_validate.py            Tableau 数据层与阶段五一致性校验
4. reports/**/*.json 与 data/tableau/validation.json 可解析
5. reports/**/*.html 本地链接存在性
6. README.md、docs/*.md 相对链接存在性
7. reports/phase6/screenshots 7 张截图存在且分辨率达标

用法：D:\\anaconda\\python.exe scripts\\run_checks.py
任一项失败返回非零退出码。
"""
from pathlib import Path
from urllib.parse import unquote
import ast
import json
import os
import re
import struct
import subprocess
import sys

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


def main():
    ok = True
    ok &= check_python_syntax()
    ok &= run_step("phase6_check.py", [PY, str(ROOT / "scripts" / "phase6_check.py")])
    ok &= run_step("phase7_validate.py", [PY, str(ROOT / "scripts" / "phase7_validate.py")])
    ok &= check_json()
    ok &= check_html_links()
    ok &= check_markdown_links()
    ok &= check_screenshots()
    print("ALL CHECKS PASS" if ok else "CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
