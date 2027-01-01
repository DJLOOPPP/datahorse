"""浏览器看板交互 E2E（Edge headless + CDP）。

用法：
    python scripts/browser_e2e.py [--shots DIR]

覆盖：
- 首屏经营总览 KPI / 图表 / 20 个趋势节点
- 四个主题页签切换与各自 KPI / 图表数量
- 月份筛选（2018-08、2018-05）与页签组合
- 趋势节点点击联动月份筛选、重置筛选
- 页面无未捕获 JS 异常、无“加载失败 / 正在加载”残留

依赖：websocket-client、requests、本机 Microsoft Edge。
缺少依赖或 Edge 时打印 SKIP 并退出 0。
"""
from __future__ import annotations

import argparse
import base64
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "reports" / "tableau"
EDGE_CANDIDATES = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]

# 期望值全部来自 reports/tableau/data/*.csv 的同一套口径（见 build_browser_data.py）
OVERVIEW_FULL = ["R$ 13,181,027", "96,211", "93,104", "R$ 137"]
COMMERCIAL_FULL = ["R$ 13,181,027", "74", "2,945", "93.1%"]
CUSTOMER_FULL = ["2,789", "1,684", "R$ 15,375,875", "100,473"]
FULFILLMENT_FULL = ["27", "93.2%", "96,211", "12.5 天"]
OVERVIEW_2018_08 = ["R$ 838,577", "6,351", "6,310", "R$ 132"]
OVERVIEW_2017_11 = ["R$ 987,765", "7,289", "7,183", "R$ 136"]
COMMERCIAL_2018_05 = ["R$ 977,545", "65", "1,105", "93.3%"]
CUSTOMER_2018_08 = ["38", "166", "R$ 985,414", "6,535"]
FULFILLMENT_2018_08 = ["26", "93.8%", "6,351", "7.7 天"]
TAB_CHARTS = {
    "overview": ["月度客单价趋势", "月度商品成交额", "月度订单量"],
    "commercial": ["月度商品成交额趋势", "类目成交额 Top 12", "商家成交额 Top 10", "商家准时率 Top 10（成交额 Top 10）"],
    "customer": ["月度支付金额趋势", "月度复购买家", "支付方式金额", "支付方式笔数"],
    "fulfillment": ["月度准时率趋势", "州准时率 Top 12（订单量 Top 12）", "州订单量 Top 12"],
}


def free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def find_edge() -> Path | None:
    for candidate in EDGE_CANDIDATES:
        if candidate.exists():
            return candidate
    return None


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args) -> None:  # noqa: D401 - 静默服务日志
        return


class CDP:
    def __init__(self, url: str, websocket_mod) -> None:
        self.ws = websocket_mod.create_connection(url, timeout=20, suppress_origin=True)
        self.next_id = 0
        self.events: list[dict] = []

    def call(self, method: str, **params):
        self.next_id += 1
        mid = self.next_id
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})
            self.events.append(msg)

    def evaluate(self, expression: str):
        result = self.call(
            "Runtime.evaluate",
            expression=expression,
            returnByValue=True,
            awaitPromise=True,
            userGesture=True,
        )
        if result.get("exceptionDetails"):
            raise RuntimeError(
                "JS exception: " + json.dumps(result["exceptionDetails"], ensure_ascii=False)[:800]
            )
        return result.get("result", {}).get("value")

    def wait(self, expression: str, description: str, timeout: float = 15.0):
        deadline = time.time() + timeout
        last = None
        while time.time() < deadline:
            try:
                last = self.evaluate(expression)
            except Exception:
                last = None
            if last:
                return last
            time.sleep(0.15)
        raise AssertionError(f"等待超时：{description}（最后结果 {last!r}）")

    def close(self) -> None:
        try:
            self.ws.close()
        except Exception:
            pass


def active_kpis(cdp: CDP) -> list[str]:
    return cdp.evaluate(
        "[...document.querySelectorAll('.panel.active .kpi-value')].map(e => e.textContent.trim())"
    )


def expect_kpis(cdp: CDP, tab: str, expected: list[str], label: str) -> None:
    expression = (
        "(function() {"
        f"const p = document.getElementById({json.dumps(tab)});"
        "if (!p || !p.classList.contains('active')) return false;"
        "return JSON.stringify([...p.querySelectorAll('.kpi-value')].map(e => e.textContent.trim()))"
        f" === JSON.stringify({json.dumps(expected, ensure_ascii=False)});"
        "})()"
    )
    cdp.wait(expression, f"{label} KPI={expected}")
    actual = active_kpis(cdp)
    assert actual == expected, f"{label}: KPI 期望 {expected}，实际 {actual}"


def expect_charts(cdp: CDP, tab: str, label: str) -> None:
    actual = cdp.evaluate(
        "[...document.querySelectorAll('.panel.active .chart h2')].map(e => e.textContent.trim())"
    )
    expected = TAB_CHARTS[tab]
    assert actual == expected, f"{label}: 图表期望 {expected}，实际 {actual}"


def click_tab(cdp: CDP, tab: str) -> None:
    cdp.evaluate(f"document.querySelector('.tabs button[data-tab=\"{tab}\"]').click()")
    cdp.wait(
        f"document.querySelector('.tabs button.active')?.dataset.tab === {json.dumps(tab)} && "
        f"document.getElementById({json.dumps(tab)}).classList.contains('active')",
        f"页签 {tab} 激活",
    )
    pressed = cdp.evaluate(
        f"document.querySelector('.tabs button[data-tab=\"{tab}\"]').getAttribute('aria-pressed')"
    )
    assert pressed == "true", f"页签 {tab} aria-pressed 应为 true，实际 {pressed}"


def set_month(cdp: CDP, month: str) -> None:
    cdp.evaluate(
        "(function() {"
        "const s = document.getElementById('monthFilter');"
        f"s.value = {json.dumps(month)};"
        "s.dispatchEvent(new Event('change', { bubbles: true }));"
        "})()"
    )


def filter_state(cdp: CDP) -> str:
    return cdp.evaluate("document.getElementById('filterState').textContent.trim()")


def run(shots_dir: Path | None) -> None:
    try:
        import requests
        import websocket
    except ImportError as exc:
        print(f"SKIP: 缺少依赖（{exc}），未执行浏览器 E2E")
        return

    edge = find_edge()
    if edge is None:
        print("SKIP: 未找到 Microsoft Edge，未执行浏览器 E2E")
        return

    handler = partial(QuietHandler, directory=str(SITE))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server.daemon_threads = True
    http_port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()

    debug_port = free_port()
    profile = tempfile.mkdtemp(prefix="olist-edge-")
    proc = subprocess.Popen(
        [
            str(edge),
            f"--remote-debugging-port={debug_port}",
            f"--user-data-dir={profile}",
            "--headless=new",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-gpu",
            "--hide-scrollbars",
            "--window-size=1440,1700",
            "--remote-allow-origins=*",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    cdp = None
    try:
        base = f"http://127.0.0.1:{debug_port}"
        targets = None
        deadline = time.time() + 25
        while time.time() < deadline:
            try:
                resp = requests.get(base + "/json/list", timeout=2)
                if resp.ok and resp.json():
                    targets = resp.json()
                    break
            except Exception:
                pass
            time.sleep(0.2)
        if not targets:
            raise RuntimeError("Edge 调试端口未就绪")
        page = next((t for t in targets if t.get("type") == "page"), None)
        if page is None:
            page = requests.put(base + "/json/new?about:blank", timeout=5).json()
        cdp = CDP(page["webSocketDebuggerUrl"], websocket)
        cdp.call("Page.enable")
        cdp.call("Runtime.enable")
        cdp.call(
            "Page.addScriptToEvaluateOnNewDocument",
            source=(
                "window.__e2eErrors = [];"
                "window.addEventListener('error', function (e) {"
                "  window.__e2eErrors.push(String(e.message || e.error || 'error'));"
                "});"
                "window.addEventListener('unhandledrejection', function (e) {"
                "  window.__e2eErrors.push('unhandled:' + String(e.reason));"
                "});"
            ),
        )
        cdp.call(
            "Emulation.setDeviceMetricsOverride",
            width=1280,
            height=1500,
            deviceScaleFactor=1,
            mobile=False,
        )
        cdp.call("Page.navigate", url=f"http://127.0.0.1:{http_port}/index.html")
        cdp.wait(
            "document.readyState === 'complete' && "
            "!!document.querySelector('#overview .kpi-value') && "
            "document.querySelectorAll('#overview .trend-point').length === 20",
            "首屏经营总览渲染",
            timeout=25,
        )
        print("[PASS] 首屏渲染：经营总览 4 个 KPI + 20 个趋势节点")

        # 1. 首屏总览
        expect_kpis(cdp, "overview", OVERVIEW_FULL, "首屏总览")
        expect_charts(cdp, "overview", "首屏总览")
        state = filter_state(cdp)
        assert "全部月份" in state and "20 个自然月" in state, f"筛选状态异常：{state}"
        bars = cdp.evaluate(
            "[...document.querySelectorAll('#overview .bars')].map(b => b.querySelectorAll('.bar-wrap').length)"
        )
        assert bars == [20, 20], f"首屏月度数期望 [20, 20]，实际 {bars}"

        # 2. 页签切换
        for tab, expected in [
            ("commercial", COMMERCIAL_FULL),
            ("customer", CUSTOMER_FULL),
            ("fulfillment", FULFILLMENT_FULL),
            ("overview", OVERVIEW_FULL),
        ]:
            click_tab(cdp, tab)
            expect_kpis(cdp, tab, expected, f"页签 {tab}")
            expect_charts(cdp, tab, f"页签 {tab}")
            print(f"[PASS] 页签切换：{tab}（KPI/图表正确）")

        # 2b. 排行口径与 Tableau 工作簿一致（Top N 候选集 + 比率排序）
        click_tab(cdp, "commercial")
        ontime = cdp.evaluate(
            "[...document.querySelectorAll('#commercial .chart')[3].querySelectorAll('.hbar .val')]"
            ".map(e => e.textContent.trim())"
        )
        assert ontime[:3] == ["96.6%", "95.2%", "94.6%"], f"商家准时率排名异常：{ontime}"
        click_tab(cdp, "fulfillment")
        states = cdp.evaluate(
            "[...document.querySelectorAll('#fulfillment .chart')[1].querySelectorAll('.hbar .val')]"
            ".map(e => e.textContent.trim())"
        )
        assert states[:3] == ["95.9%", "95.5%", "95.4%"], f"州准时率排名异常：{states}"
        click_tab(cdp, "overview")
        print("[PASS] 排行口径：商家/州准时率排名与 Tableau Top N 口径一致")

        # 3. 月份筛选：总览 2018-08
        set_month(cdp, "2018-08")
        expect_kpis(cdp, "overview", OVERVIEW_2018_08, "总览筛选 2018-08")
        assert "2018-08" in filter_state(cdp), "筛选状态未显示 2018-08"
        active = cdp.evaluate(
            "[...document.querySelectorAll('#overview .trend-point.active')].map(e => e.dataset.month)"
        )
        assert active == ["2018-08"], f"趋势高亮期望 ['2018-08']，实际 {active}"
        bars = cdp.evaluate(
            "[...document.querySelectorAll('#overview .bars')].map(b => "
            "[...b.querySelectorAll('.bar-label')].map(x => x.textContent.trim()))"
        )
        assert bars == [["18-08"], ["18-08"]], f"筛选后月度柱期望单柱 18-08，实际 {bars}"
        print("[PASS] 月份筛选：总览 2018-08 KPI/柱图/趋势高亮正确")

        # 4. 组合：商品与商家 + 2018-05
        click_tab(cdp, "commercial")
        set_month(cdp, "2018-05")
        expect_kpis(cdp, "commercial", COMMERCIAL_2018_05, "商品与商家筛选 2018-05")
        expect_charts(cdp, "commercial", "商品与商家筛选 2018-05")
        print("[PASS] 组合筛选：商品与商家 + 2018-05 正确")

        # 5. 组合：用户与支付 + 2018-08
        click_tab(cdp, "customer")
        set_month(cdp, "2018-08")
        expect_kpis(cdp, "customer", CUSTOMER_2018_08, "用户与支付筛选 2018-08")
        print("[PASS] 组合筛选：用户与支付 + 2018-08 正确")

        # 6. 组合：物流履约 + 2018-08
        click_tab(cdp, "fulfillment")
        expect_kpis(cdp, "fulfillment", FULFILLMENT_2018_08, "物流履约筛选 2018-08")
        print("[PASS] 组合筛选：物流履约 + 2018-08 正确")

        # 7. 重置 + 趋势节点点击联动
        cdp.evaluate("document.getElementById('resetFilter').click()")
        expect_kpis(cdp, "fulfillment", FULFILLMENT_FULL, "重置筛选（物流履约）")
        assert cdp.evaluate("document.getElementById('monthFilter').value") == "all"

        click_tab(cdp, "overview")
        expect_kpis(cdp, "overview", OVERVIEW_FULL, "重置后总览")
        cdp.evaluate(
            "document.querySelector('#overview .trend-point[data-month=\"2017-11\"]')"
            ".dispatchEvent(new MouseEvent('click', { bubbles: true }))"
        )
        cdp.wait(
            "document.getElementById('monthFilter').value === '2017-11'",
            "趋势点击后筛选框联动 2017-11",
        )
        expect_kpis(cdp, "overview", OVERVIEW_2017_11, "趋势点击 2017-11")
        active = cdp.evaluate(
            "[...document.querySelectorAll('#overview .trend-point.active')].map(e => e.dataset.month)"
        )
        assert active == ["2017-11"], f"趋势高亮期望 ['2017-11']，实际 {active}"
        print("[PASS] 趋势节点点击：联动筛选 2017-11 且高亮正确")

        cdp.evaluate("document.getElementById('resetFilter').click()")
        expect_kpis(cdp, "overview", OVERVIEW_FULL, "最终重置")
        assert cdp.evaluate("document.getElementById('monthFilter').value") == "all"
        active = cdp.evaluate("document.querySelectorAll('#overview .trend-point.active').length")
        assert active == 0, f"重置后不应有高亮节点，实际 {active}"
        assert "全部月份" in filter_state(cdp)
        print("[PASS] 重置筛选：恢复全窗口 KPI 与全部月份")

        # 8. 错误与残留检查
        errors = cdp.evaluate("window.__e2eErrors || []")
        exceptions = [
            e for e in cdp.events if e.get("method") in ("Runtime.exceptionThrown", "Runtime.consoleAPICalled")
            and (e.get("method") == "Runtime.exceptionThrown")
        ]
        assert not errors, f"页面存在未捕获错误：{errors}"
        assert not exceptions, f"浏览器上报未捕获异常：{exceptions[:2]}"
        leftovers = cdp.evaluate(
            "[...document.querySelectorAll('.panel')].filter(p => "
            "p.textContent.includes('看板加载失败') || p.textContent.includes('正在加载看板数据')).length"
        )
        assert leftovers == 0, "仍存在加载失败/正在加载残留"
        print("[PASS] 无未捕获 JS 异常、无加载失败残留")

        # 9. 可选截图（四个主题 + 全窗口）
        if shots_dir is not None:
            shots_dir.mkdir(parents=True, exist_ok=True)
            for tab, expected in [
                ("overview", OVERVIEW_FULL),
                ("commercial", COMMERCIAL_FULL),
                ("customer", CUSTOMER_FULL),
                ("fulfillment", FULFILLMENT_FULL),
            ]:
                click_tab(cdp, tab)
                expect_kpis(cdp, tab, expected, f"截图 {tab}")
                shot = cdp.call("Page.captureScreenshot", format="png", captureBeyondViewport=True)
                target = shots_dir / f"browser_{tab}.png"
                target.write_bytes(base64.b64decode(shot["data"]))
                print(f"[SHOT] {target}")

        print("BROWSER E2E PASS")
    finally:
        if cdp is not None:
            cdp.close()
        try:
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                capture_output=True,
                check=False,
            )
        except Exception:
            proc.kill()
        try:
            server.shutdown()
            server.server_close()
        except Exception:
            pass
        shutil.rmtree(profile, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="浏览器看板交互 E2E（Edge headless + CDP）")
    parser.add_argument("--shots", type=Path, default=None, help="可选：保存四个主题截图到该目录")
    args = parser.parse_args()
    try:
        run(args.shots)
    except Exception as exc:  # noqa: BLE001 - CLI 顶层错误输出
        print(f"BROWSER E2E FAIL: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
