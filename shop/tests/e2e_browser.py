"""
Reproducible, sanitized headless Chrome/Edge CDP end-to-end verification script.

Features:
- Uses repository-relative paths only (no hardcoded user folders or credentials).
- Runs against an isolated disposable SQLite DB inside tempfile.TemporaryDirectory().
- Supports both datasets (`--dataset academic` [default] or `--dataset exhibition`).
- Supports `--offline` mode (`MAP * ~NOTFOUND, EXCLUDE 127.0.0.1`) failing on ANY external HTTP(S) load!
- Cleans up all temp profiles, temp DBs, server sockets, and browser processes on exit.

Usage:
    .venv/Scripts/python.exe shop/tests/e2e_browser.py
    .venv/Scripts/python.exe shop/tests/e2e_browser.py --dataset exhibition --offline
"""

import argparse
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer

REPO_DIR = Path(__file__).resolve().parents[2]


def find_browser_binary() -> str:
    """Locate a Chromium-based browser executable without relying on hardcoded user paths."""
    env_path = os.environ.get("CARTIQ_BROWSER_PATH", "").strip()
    if env_path and Path(env_path).is_file():
        return env_path

    candidates = [
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chrome"),
        shutil.which("msedge"),
        os.path.join(os.environ.get("PROGRAMFILES", ""), "Google", "Chrome", "Application", "chrome.exe"),
        os.path.join(os.environ.get("PROGRAMFILES(X86)", ""), "Google", "Chrome", "Application", "chrome.exe"),
        os.path.join(os.environ.get("PROGRAMFILES(X86)", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
    ]
    for path in candidates:
        if path and Path(path).is_file():
            return str(path)
    raise FileNotFoundError(
        "No Chrome/Edge browser binary found. Set CARTIQ_BROWSER_PATH to run headless E2E verification."
    )


class ThreadedWSGIServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


class QuietHandler(WSGIRequestHandler):
    def log_message(self, format, *args):
        pass


class CDPClient:
    """Minimal pure-stdlib RFC 6455 WebSocket client for Chrome DevTools Protocol."""

    def __init__(self, ws_url: str):
        assert ws_url.startswith("ws://")
        rest = ws_url[5:]
        host_port, path = rest.split("/", 1)
        host, port_s = host_port.split(":")
        self.sock = socket.create_connection((host, int(port_s)), timeout=15)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET /{path} HTTP/1.1\r\n"
            f"Host: {host_port}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode("ascii"))
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("WebSocket handshake closed unexpectedly")
            buf += chunk
        header_end = buf.index(b"\r\n\r\n") + 4
        assert b"HTTP/1.1 101 " in buf[:header_end], buf[:header_end]
        self._recv_buf = bytearray(buf[header_end:])
        self._msg_id = 0
        self.events = []

    def _read_exact(self, n: int) -> bytes:
        while len(self._recv_buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise RuntimeError("WebSocket connection closed")
            self._recv_buf.extend(chunk)
        out = bytes(self._recv_buf[:n])
        del self._recv_buf[:n]
        return out

    def _recv_message(self) -> dict:
        chunks = []
        while True:
            b1, b2 = self._read_exact(2)
            fin = (b1 & 0x80) != 0
            opcode = b1 & 0x0F
            masked = (b2 & 0x80) != 0
            length = b2 & 0x7F
            if length == 126:
                (length,) = struct.unpack("!H", self._read_exact(2))
            elif length == 127:
                (length,) = struct.unpack("!Q", self._read_exact(8))
            mask = self._read_exact(4) if masked else b""
            payload = self._read_exact(length)
            if masked:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if opcode == 0x8:
                raise RuntimeError("CDP closed socket")
            if opcode == 0x9:
                self._send_raw(0xA, payload)
                continue
            if opcode == 0xA:
                continue
            chunks.append(payload)
            if fin:
                return json.loads(b"".join(chunks).decode("utf-8"))

    def _send_raw(self, opcode: int, data: bytes):
        mask = os.urandom(4)
        header = bytearray([0x80 | opcode])
        n = len(data)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", n))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", n))
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(bytes(header) + masked)

    def call(self, method: str, params=None):
        self._msg_id += 1
        target_id = self._msg_id
        msg = json.dumps({"id": target_id, "method": method, "params": params or {}}).encode("utf-8")
        self._send_raw(0x1, msg)
        while True:
            resp = self._recv_message()
            if resp.get("id") == target_id:
                if "error" in resp:
                    raise RuntimeError(f"CDP error on {method}: {resp['error']}")
                return resp.get("result", {})
            self.events.append(resp)

    def eval_js(self, expr: str):
        res = self.call(
            "Runtime.evaluate",
            {
                "expression": f"(async () => {{ {expr} }})()",
                "awaitPromise": True,
                "returnByValue": True,
            },
        )
        if "exceptionDetails" in res:
            raise RuntimeError(f"JS exception: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")

    def drain_events(self):
        self.call("Runtime.evaluate", {"expression": "1", "returnByValue": True})
        out = list(self.events)
        self.events.clear()
        return out

    def navigate_and_wait(self, url: str):
        self.events.clear()
        self.call("Page.navigate", {"url": url})
        deadline = time.time() + 25
        while time.time() < deadline:
            if any(ev.get("method") == "Page.loadEventFired" for ev in self.events):
                time.sleep(0.25)
                return
            ev = self._recv_message()
            self.events.append(ev)
            if ev.get("method") == "Page.loadEventFired":
                time.sleep(0.25)
                return
        raise TimeoutError(f"Timed out loading {url}")

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def capture_png(cdp, screenshot_dir, filename):
    """Capture a page screenshot if screenshot_dir was specified."""
    if not screenshot_dir:
        return
    out_dir = Path(screenshot_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    res = cdp.call("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": True})
    data = res.get("data")
    if data:
        (out_dir / filename).write_bytes(base64.b64decode(data))


def main():
    parser = argparse.ArgumentParser(description="CartIQ Headless Chrome CDP Verification")
    parser.add_argument("--dataset", choices=["academic", "exhibition"], default="academic")
    parser.add_argument("--offline", action="store_true", help="Block all non-127.0.0.1 hostnames in Chromium")
    parser.add_argument("--screenshot-dir", default="", help="Optional directory to save desktop/tablet/mobile PNG captures")
    args = parser.parse_args()

    browser_bin = find_browser_binary()
    sys.path.insert(0, str(REPO_DIR))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "cartiq.settings")

    import django
    from django.conf import settings
    from django.contrib.staticfiles.handlers import StaticFilesHandler
    from django.core.management import call_command
    from django.core.wsgi import get_wsgi_application
    from django.db import connection, connections

    with tempfile.TemporaryDirectory(prefix="cartiq_e2e_") as tmp_root:
        tmp_path = Path(tmp_root)
        temp_db = tmp_path / f"e2e_{args.dataset}.sqlite3"
        chrome_profile = tmp_path / "chrome_profile"
        chrome_profile.mkdir(parents=True, exist_ok=True)

        django.setup()
        settings.DATABASES["default"]["NAME"] = str(temp_db)
        connections["default"].settings_dict["NAME"] = str(temp_db)
        connections.close_all()
        assert str(connection.settings_dict["NAME"]) == str(temp_db)

        if args.dataset == "exhibition":
            call_command("prepare_exhibition_db", db_path=str(temp_db), reset=True, verbosity=0)
            connections.close_all()
            settings.DATABASES["default"]["NAME"] = str(temp_db)
            connections["default"].settings_dict["NAME"] = str(temp_db)
        else:
            call_command("migrate", verbosity=0)
            call_command("seed_demo", verbosity=0)

        http_port = free_port()
        cdp_port = free_port()
        base_url = f"http://127.0.0.1:{http_port}"

        wsgi_app = StaticFilesHandler(get_wsgi_application())
        httpd = ThreadedWSGIServer(("127.0.0.1", http_port), QuietHandler)
        httpd.set_app(wsgi_app)
        server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        server_thread.start()

        with urllib.request.urlopen(f"{base_url}/", timeout=5) as smoke:
            assert smoke.status == 200, f"Smoke GET / returned {smoke.status}"

        chrome_flags = [
            browser_bin,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            f"--remote-debugging-port={cdp_port}",
            f"--user-data-dir={chrome_profile}",
            "--window-size=1440,900",
        ]
        if args.offline:
            chrome_flags.append("--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1")
        chrome_flags.append("about:blank")

        chrome_proc = subprocess.Popen(chrome_flags, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        cdp = None
        try:
            ws_url = None
            for _ in range(40):
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json/list", timeout=1) as r:
                        tabs = json.loads(r.read().decode("utf-8"))
                        page = next((t for t in tabs if t.get("type") == "page"), None)
                        if page:
                            ws_url = page["webSocketDebuggerUrl"]
                            break
                except Exception:
                    time.sleep(0.15)
            assert ws_url, "Chrome CDP endpoint did not become ready"

            cdp = CDPClient(ws_url)
            cdp.call("Page.enable")
            cdp.call("Runtime.enable")
            cdp.call("Network.enable")

            network_errors = []
            console_errors = []
            req_urls = {}

            def check_events(allow_expected_400=False):
                for ev in cdp.drain_events():
                    m = ev.get("method")
                    if m == "Network.requestWillBeSent":
                        p = ev.get("params", {})
                        req_urls[p.get("requestId")] = p.get("request", {}).get("url", "")
                    elif m == "Runtime.consoleAPICalled":
                        p = ev.get("params", {})
                        if p.get("type") == "error":
                            txt = " ".join(str(a.get("value", a.get("description", ""))) for a in p.get("args", []))
                            console_errors.append(txt)
                    elif m == "Runtime.exceptionThrown":
                        console_errors.append(json.dumps(ev.get("params", {})))
                    elif m == "Network.loadingFailed":
                        p = ev.get("params", {})
                        u = req_urls.get(p.get("requestId"), "")
                        if u.endswith("/favicon.ico") or p.get("canceled"):
                            continue
                        network_errors.append(f"LOAD_FAILED {p.get('errorText')} {u}")
                    elif m == "Network.responseReceived":
                        resp = ev.get("params", {}).get("response", {})
                        status = resp.get("status", 200)
                        url = resp.get("url", "")
                        if status >= 400:
                            if url.endswith("/favicon.ico"):
                                continue
                            if allow_expected_400 and status == 400:
                                continue
                            network_errors.append(f"HTTP {status} {url}")

            def wait_ready(seconds=1.2):
                time.sleep(seconds)
                deadline = time.time() + 10
                while time.time() < deadline:
                    if cdp.eval_js("return document.readyState;") == "complete":
                        time.sleep(0.25)
                        return
                    time.sleep(0.1)

            results = {"dataset": args.dataset, "offline": args.offline}

            # Verify Bootstrap & Plotly CSS/JS loaded cleanly locally (critical when --offline is enabled)
            cdp.navigate_and_wait(f"{base_url}/")
            has_bootstrap_css = cdp.eval_js(
                "return [...document.styleSheets].some(s => (s.href || '').includes('bootstrap.min.css'));"
            )
            has_bootstrap_js = cdp.eval_js("return typeof window.bootstrap !== 'undefined';")
            assert has_bootstrap_css and has_bootstrap_js, "Local Bootstrap CSS/JS failed to load!"
            results["0_local_offline_assets"] = "PASS"

            # 0b. Anonymous Canvas exploration & zero DB mutation verification
            from shop.models import Cart as CartModel, CartItem as CartItemModel
            before_carts = CartModel.objects.count()
            before_cart_items = CartItemModel.objects.count()
            _run_canvas_anonymous_flow(
                cdp,
                base_url,
                args.dataset,
                check_events,
                wait_ready,
                results,
                screenshot_dir=args.screenshot_dir,
            )
            assert (
                CartModel.objects.count() == before_carts
                and CartItemModel.objects.count() == before_cart_items
            ), "Anonymous Canvas exploration must never create or mutate DB carts"

            # 1. Home & anonymous Add-to-Cart redirect guard
            cdp.navigate_and_wait(f"{base_url}/")
            wait_ready(0.5)
            home_text = cdp.eval_js("return document.body.innerText;")
            assert "82 Automated Verifications" not in home_text
            assert "MIL-STD" not in home_text
            cdp.eval_js("document.querySelector('.btn-add-to-cart').click();")
            time.sleep(0.35)
            toast_after_anon = cdp.eval_js("return (document.getElementById('cart-toast-body') || {}).textContent || '';")
            assert "Added to cart" not in toast_after_anon
            wait_ready(1.1)
            assert "/login/" in cdp.eval_js("return window.location.pathname;")
            check_events()
            results["1_home_and_anon_add_guard"] = "PASS"

            # 2. Registration & auth
            cdp.navigate_and_wait(f"{base_url}/register/")
            cdp.eval_js("""
                document.querySelector('input[name="username"]').value = 'demo_shopper';
                document.querySelector('input[name="first_name"]').value = 'Demo';
                document.querySelector('input[name="last_name"]').value = 'Shopper';
                document.querySelector('input[name="email"]').value = 'demo.shopper@cartiq.example';
                document.querySelector('input[name="password1"]').value = 'StrongPass!987';
                document.querySelector('input[name="password2"]').value = 'StrongPass!987';
                document.querySelector('form button[type="submit"]').click();
            """)
            wait_ready(1.0)
            assert cdp.eval_js("return document.body.innerText.includes('demo_shopper');")
            check_events()
            results["2_registration_and_login"] = "PASS"

            if args.dataset == "academic":
                _run_academic_flows(cdp, base_url, check_events, wait_ready, results)
            else:
                _run_exhibition_flows(cdp, base_url, check_events, wait_ready, results)

            # Authenticated Canvas flow (login isolation, Undo/Redo, Reset confirm, Apply Setup to Cart)
            _run_canvas_authenticated_flow(
                cdp,
                base_url,
                args.dataset,
                check_events,
                wait_ready,
                results,
                screenshot_dir=args.screenshot_dir,
            )

            # Desktop -> Tablet (768px) -> Mobile (390px) overflow & visual verification
            responsive_preset = "exhibition-tight-repair" if args.dataset == "exhibition" else "academic-tight-rescue"
            cdp.call("Emulation.setDeviceMetricsOverride", {"width": 768, "height": 1024, "deviceScaleFactor": 1, "mobile": False})
            cdp.navigate_and_wait(f"{base_url}/canvas/?preset={responsive_preset}")
            wait_ready(0.9)
            tablet_overflow = cdp.eval_js("return document.documentElement.scrollWidth - document.documentElement.clientWidth;")
            assert tablet_overflow == 0, f"Tablet 768px horizontal overflow on /canvas/: {tablet_overflow}"
            capture_png(cdp, args.screenshot_dir, f"canvas_{args.dataset}_tablet_768.png")
            results["8a_canvas_tablet_768px_overflow_px"] = tablet_overflow

            # Mobile 390px overflow check
            cdp.call("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True})
            overflows = {}
            for route in ["/", "/products/", "/setup/builder/", f"/canvas/?preset={responsive_preset}"]:
                cdp.navigate_and_wait(f"{base_url}{route}")
                wait_ready(0.8)
                clean_route = route.split("?")[0]
                overflows[clean_route] = cdp.eval_js("return document.documentElement.scrollWidth - document.documentElement.clientWidth;")
                assert overflows[clean_route] == 0, f"Mobile horizontal overflow on {clean_route}: {overflows[clean_route]}"
                if clean_route == "/canvas/":
                    capture_png(cdp, args.screenshot_dir, f"canvas_{args.dataset}_mobile_390.png")
            results["8_mobile_390px_overflow_px"] = overflows

            assert not console_errors, f"Console errors: {console_errors}"
            assert not network_errors, f"Network errors: {network_errors}"

            print("=== SANITIZED HEADLESS CHROME E2E VERIFICATION RESULTS ===")
            print(json.dumps({"results": results, "console_errors": console_errors, "network_errors": network_errors}, indent=2))
        finally:
            if cdp:
                cdp.close()
            chrome_proc.terminate()
            try:
                chrome_proc.wait(timeout=5)
            except Exception:
                chrome_proc.kill()
            httpd.shutdown()
            connections.close_all()


def _run_academic_flows(cdp, base_url, check_events, wait_ready, results):
    cdp.navigate_and_wait(f"{base_url}/products/?category=laptops&role=primary&min_price=40000&max_price=60000&brand=NovaBook")
    cat_text = cdp.eval_js("return document.body.innerText;")
    assert "NovaBook Pro 15.6 USB-C" in cat_text and "SwiftBook Air 13.3 Thunderbolt" not in cat_text
    assert not cdp.eval_js("return document.body.innerHTML.includes('&role=&');")

    cdp.navigate_and_wait(f"{base_url}/products/?min_price=5000&max_price=1000")
    assert "Minimum price cannot be greater than maximum price" in cdp.eval_js("return document.body.innerText;")

    cdp.navigate_and_wait(f"{base_url}/products/?page=2&role=accessory")
    assert "page=1" in cdp.eval_js("return document.body.innerHTML;") or "Previous" in cdp.eval_js("return document.body.innerText;")

    cdp.navigate_and_wait(f"{base_url}/products/novabook-pro-156-usb-c-l1/")
    detail_text = cdp.eval_js("return document.body.innerText;")
    assert "Certified" not in detail_text and "50,000" in detail_text
    cdp.eval_js("document.querySelector('button[onclick*=\"addToCart\"]').click();")
    time.sleep(0.7)
    check_events()
    results["3_catalogue_filter_detail_add"] = "PASS"

    cdp.navigate_and_wait(f"{base_url}/products/?q=ErgoSlide")
    cdp.eval_js("document.querySelector('.btn-add-to-cart').click();")
    time.sleep(0.5)
    cdp.navigate_and_wait(f"{base_url}/products/?q=ProConnect")
    cdp.eval_js("document.querySelector('.btn-add-to-cart').click();")
    time.sleep(0.5)
    check_events()

    cdp.navigate_and_wait(f"{base_url}/cart/")
    time.sleep(0.4)
    rec_text = cdp.eval_js("return (document.getElementById('recommendations-grid') || document.body).innerText;")
    assert "LightPath Lightning Cable" not in rec_text and "CompactCase 13.3" not in rec_text

    cdp.eval_js("document.getElementById('budget-input').value = '55000'; setBudget();")
    wait_ready(1.0)
    assert cdp.eval_js("return document.getElementById('display-total').textContent;") == "58,500"
    assert cdp.eval_js("return document.getElementById('display-budget').textContent;") == "₹55,000"
    assert "Over Budget" in cdp.eval_js("return document.getElementById('display-remaining').textContent;")
    assert "progress-danger" in cdp.eval_js("return document.getElementById('budget-meter').className;")

    cdp.eval_js("""
        const rows = [...document.querySelectorAll('#cart-items-tbody tr')];
        const m2Row = rows.find(r => r.innerText.includes('ErgoSlide'));
        m2Row.querySelector('[id^="lock-btn-"]').click();
    """)
    wait_ready(1.0)

    cdp.eval_js("document.getElementById('btn-run-optimizer').click();")
    time.sleep(0.8)
    diff_text = cdp.eval_js("return document.getElementById('optimizer-preview-card').innerText;")
    assert "ProConnect Thunderbolt Hub" in diff_text and "ConnectAll USB-C Hub" in diff_text and "4,000" in diff_text

    cdp.eval_js("document.getElementById('btn-accept-proposal').click();")
    wait_ready(1.0)
    assert cdp.eval_js("return document.getElementById('display-total').textContent;") == "54,500"
    check_events()
    results["4_cart_budget_lock_optimize_accept"] = "PASS"

    cdp.navigate_and_wait(f"{base_url}/setup/builder/?goal=gaming")
    assert cdp.eval_js("return document.getElementById('goal-select').value;") == "gaming"
    assert "High-refresh" in cdp.eval_js("return document.getElementById('goal-desc-text').innerText;")

    cdp.eval_js("""
        document.getElementById('goal-select').value = 'home_office';
        updateGoalDescription();
        document.getElementById('builder-budget-input').value = '52500';
        document.getElementById('strategy-select').value = 'max_suitability';
        document.getElementById('algorithm-select').value = 'greedy';
        runSetupOptimizer();
    """)
    time.sleep(0.8)
    assert "Greedy Heuristic Infeasible" in cdp.eval_js("return document.getElementById('infeasible-status-badge').innerText;")

    cdp.eval_js("document.getElementById('algorithm-select').value = 'backtracking'; runSetupOptimizer();")
    time.sleep(0.8)
    assert "Exact Optimal" in cdp.eval_js("return document.getElementById('solution-status-badge').innerText;")
    assert cdp.eval_js("return document.getElementById('sol-cost').textContent;") == "52,300"

    from shop.models import Cart, Product
    b2_id = Product.objects.get(sku="B2").pk
    l1_id = Product.objects.get(sku="L1").pk
    fail_status = cdp.eval_js(f"""
        const csrf = document.querySelector('meta[name="csrf-token"]').content;
        const r = await fetch('/cart/bundle/add/', {{
            method: 'POST',
            headers: {{'Content-Type': 'application/json', 'X-CSRFToken': csrf}},
            body: JSON.stringify({{replace_cart: true, budget_paise: 9000000, bundle_items: [{{product_id: {l1_id}, quantity: 1}}, {{product_id: {b2_id}, quantity: 1}}]}})
        }});
        return r.status;
    """)
    assert fail_status == 400
    assert Cart.objects.get(user__username="demo_shopper").items.count() == 3
    check_events(allow_expected_400=True)
    results["5_setup_builder_and_replace_rollback"] = "PASS"

    cdp.navigate_and_wait(f"{base_url}/checkout/")
    assert "54500.00" in cdp.eval_js("return document.body.innerText;")
    cdp.eval_js("document.getElementById('btn-place-order').click();")
    wait_ready(1.0)
    assert "/checkout/success/" in cdp.eval_js("return window.location.pathname;")

    cdp.navigate_and_wait(f"{base_url}/orders/")
    assert "54500.00" in cdp.eval_js("return document.body.innerText;")
    check_events()
    results["6_checkout_and_orders"] = "PASS"

    cdp.navigate_and_wait(f"{base_url}/analytics/")
    an_text = cdp.eval_js("return document.body.innerText;")
    assert "4,000" in an_text and "$S \\in [0, 100]$" not in an_text
    plotly_svgs = cdp.eval_js("return document.querySelectorAll('.js-plotly-plot svg.main-svg').length;")
    assert plotly_svgs >= 2, f"Expected live rendered Plotly charts, found {plotly_svgs}"

    cdp.eval_js("document.querySelector('footer form[action=\"/logout/\"] button[type=\"submit\"]').click();")
    wait_ready(0.8)
    assert cdp.eval_js("return window.location.pathname;") == "/"
    check_events()
    results["7_analytics_and_footer_logout"] = "PASS"


def _run_exhibition_flows(cdp, base_url, check_events, wait_ready, results):
    # 3. Expanded 80-product catalog filtering across brands, price, and Audio category
    cdp.navigate_and_wait(f"{base_url}/products/?category=audio&brand=ECHO&min_price=1000&max_price=5000")
    cat_text = cdp.eval_js("return document.body.innerText;")
    assert "ECHO Pulse Buds" in cat_text and "ECHO Reference Balanced XLR Rig" not in cat_text

    # Add NV-LP04 (jackless/USB-C only), GL-MS02 (locked mouse), VL-HB04 (₹11,499 TB4 dock) -> test compat rejection + optimization
    cdp.navigate_and_wait(f"{base_url}/products/?q=NV-LP02")
    cdp.eval_js("document.querySelector('.btn-add-to-cart').click();")
    time.sleep(0.5)
    cdp.navigate_and_wait(f"{base_url}/products/?q=GL-MS02")
    cdp.eval_js("document.querySelector('.btn-add-to-cart').click();")
    time.sleep(0.5)
    cdp.navigate_and_wait(f"{base_url}/products/?q=VL-HB04")
    cdp.eval_js("document.querySelector('.btn-add-to-cart').click();")
    time.sleep(0.5)
    check_events()
    results["3_expanded_catalogue_filter_and_add"] = "PASS"

    # 4. Cart budget defense, Default-Deny / incompatibility exclusion, lock GL-MS02, optimize VL-HB04 -> PL-HB01
    cdp.navigate_and_wait(f"{base_url}/cart/")
    time.sleep(0.4)
    rec_text = cdp.eval_js("return (document.getElementById('recommendations-grid') || document.body).innerText;")
    assert "GL-AC02" not in rec_text and "EC-AU08" not in rec_text and "VL-AC08" not in rec_text

    cdp.eval_js("document.getElementById('budget-input').value = '85000'; setBudget();")
    wait_ready(1.0)
    assert cdp.eval_js("return document.getElementById('display-total').textContent;") == "92,989"
    assert "Over Budget" in cdp.eval_js("return document.getElementById('display-remaining').textContent;")

    cdp.eval_js("""
        const rows = [...document.querySelectorAll('#cart-items-tbody tr')];
        const mRow = rows.find(r => r.innerText.includes('GLYPH Track USB-C'));
        mRow.querySelector('[id^="lock-btn-"]').click();
    """)
    wait_ready(1.0)

    cdp.eval_js("document.getElementById('btn-run-optimizer').click();")
    time.sleep(0.8)
    diff_text = cdp.eval_js("return document.getElementById('optimizer-preview-card').innerText;")
    assert "VOLT Apex 12 Thunderbolt 4 Dock" in diff_text and "PULSE 4-Port USB-A Mini Hub" in diff_text and "10,800" in diff_text

    cdp.eval_js("document.getElementById('btn-accept-proposal').click();")
    wait_ready(1.0)
    assert cdp.eval_js("return document.getElementById('display-total').textContent;") == "82,189"
    check_events()
    results["4_cart_budget_lock_optimize_accept"] = "PASS"

    # 5. Setup Studio across ALL 3 strategies on 80-product dataset (including fast Exact Optimal!)
    cdp.navigate_and_wait(f"{base_url}/setup/builder/?goal=coding")
    strategy_costs = {}
    for strat in ["balanced_value", "max_savings", "max_suitability"]:
        cdp.eval_js(f"""
            document.getElementById('builder-budget-input').value = '95000';
            document.getElementById('strategy-select').value = '{strat}';
            document.getElementById('algorithm-select').value = 'backtracking';
            runSetupOptimizer();
        """)
        time.sleep(0.9)
        badge = cdp.eval_js("return document.getElementById('solution-status-badge').innerText;")
        cost_str = cdp.eval_js("return document.getElementById('sol-cost').textContent;")
        assert "Exact Optimal" in badge or "Feasible" in badge, f"{strat} badge unexpected: {badge}"
        strategy_costs[strat] = cost_str
    check_events()
    results["5_setup_builder_all_3_strategies"] = strategy_costs

    # Verify protocol compatibility rejection in Setup Studio API (NV-LP05 lacks Thunderbolt 4 for VL-HB04)
    compat_reject = cdp.eval_js("""
        const csrf = document.querySelector('meta[name="csrf-token"]').content;
        const r = await fetch('/setup/builder/optimize/', {
            method: 'POST',
            headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf},
            body: JSON.stringify({
                goal: 'coding',
                budget_paise: 12000000,
                strategy: 'balanced_value',
                algorithm: 'backtracking',
                locked_product_skus: ['NV-LP05', 'VL-HB04']
            })
        });
        return await r.json();
    """)
    assert not compat_reject.get("feasible") and "Thunderbolt 4" in compat_reject.get("reason", ""), compat_reject
    results["5b_exhibition_compatibility_rejection"] = "PASS"

    # 6. Checkout & Orders
    cdp.navigate_and_wait(f"{base_url}/checkout/")
    assert "82189.00" in cdp.eval_js("return document.body.innerText;")
    cdp.eval_js("document.getElementById('btn-place-order').click();")
    wait_ready(1.0)
    assert "/checkout/success/" in cdp.eval_js("return window.location.pathname;")

    cdp.navigate_and_wait(f"{base_url}/orders/")
    assert "82189.00" in cdp.eval_js("return document.body.innerText;")
    check_events()
    results["6_checkout_and_orders"] = "PASS"

    # 7. Analytics offline Plotly charts & POST logout
    cdp.navigate_and_wait(f"{base_url}/analytics/")
    an_text = cdp.eval_js("return document.body.innerText;")
    assert "10,800" in an_text
    plotly_svgs = cdp.eval_js("return document.querySelectorAll('.js-plotly-plot svg.main-svg').length;")
    assert plotly_svgs >= 2, f"Expected live rendered Plotly charts, found {plotly_svgs}"

    cdp.eval_js("document.querySelector('footer form[action=\"/logout/\"] button[type=\"submit\"]').click();")
    wait_ready(0.8)
    assert cdp.eval_js("return window.location.pathname;") == "/"
    check_events()
    results["7_analytics_and_footer_logout"] = "PASS"


def _run_canvas_anonymous_flow(cdp, base_url, dataset, check_events, wait_ready, results, screenshot_dir=""):
    """Verify anonymous Canvas exploration, presets, optimization preview, and SVG edges."""
    cdp.navigate_and_wait(f"{base_url}/canvas/")
    wait_ready(0.7)
    preset_id = "exhibition-compat-default-deny" if dataset == "exhibition" else "academic-compat-conflict"
    cdp.eval_js(f"""
        const sel = document.getElementById('canvas-preset-select');
        sel.value = '{preset_id}';
        sel.dispatchEvent(new Event('change'));
    """)
    wait_ready(0.8)
    stage_text = cdp.eval_js("return document.getElementById('canvas-stage').innerText;")
    stage_lower = stage_text.lower()
    edge_count = cdp.eval_js("return document.querySelectorAll('#canvas-edges-svg path').length;")
    assert "incompatible" in stage_lower, f"Expected incompatible status badge on preset {preset_id}, got: {stage_text}"
    if dataset == "exhibition":
        assert "unknown (blocked)" in stage_lower, f"Expected Default-Deny Unknown badge on GL-AC02, got: {stage_text}"
    assert edge_count >= 2, f"Expected SVG connection edges, found {edge_count}"

    # Verify keyboard interaction on accessory node updates inspector
    inspected_after_key = cdp.eval_js("""
        const acc = document.querySelector('#canvas-accessories-grid .canvas-node-card');
        if (!acc) return '';
        acc.focus();
        acc.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
        return document.getElementById('canvas-node-inspector').innerText;
    """)
    assert "inspecting" in inspected_after_key.lower(), f"Keyboard Enter on node failed to update inspector: {inspected_after_key}"

    capture_png(cdp, screenshot_dir, f"canvas_{dataset}_desktop_conflict_1440.png")

    # Run optimization preview as anonymous visitor & apply preview to draft only
    cdp.eval_js("document.getElementById('canvas-optimize-btn').click();")
    time.sleep(0.9)
    preview_text = cdp.eval_js("return document.getElementById('canvas-opt-preview-panel').innerText;")
    assert "apply to draft" in preview_text.lower(), f"Expected feasible optimization preview, got: {preview_text}"
    cdp.eval_js("document.getElementById('canvas-apply-preview-btn').click();")
    wait_ready(0.7)
    capture_png(cdp, screenshot_dir, f"canvas_{dataset}_desktop_optimized_1440.png")
    check_events()
    results["0b_canvas_anonymous_explore_and_optimize"] = "PASS"


def _run_canvas_authenticated_flow(cdp, base_url, dataset, check_events, wait_ready, results, screenshot_dir=""):
    """Verify kiosk isolation after sign-in, Undo/Redo, Reset confirm, and explicit Apply Setup to Cart."""
    # Re-login as demo_shopper since step 7 tested footer logout
    cdp.navigate_and_wait(f"{base_url}/login/")
    cdp.eval_js("""
        document.querySelector('input[name="username"]').value = 'demo_shopper';
        document.querySelector('input[name="password"]').value = 'StrongPass!987';
        document.querySelector('form button[type="submit"]').click();
    """)
    wait_ready(0.9)
    cdp.navigate_and_wait(f"{base_url}/canvas/")
    wait_ready(0.7)

    # Confirm anonymous draft key was isolated/purged cleanly when switching to logged-in user
    leaked = cdp.eval_js("return Boolean(window.localStorage.getItem('cartiq_canvas_draft_v1_anon'));")
    assert not leaked, "Anonymous draft must be cleared when switching to an authenticated user"

    # Build a clean compatible 2-item draft + test Undo/Redo & Apply Setup to Cart
    primary_sku = "NV-LP01" if dataset == "exhibition" else "L1"
    mouse_sku = "GL-MS02" if dataset == "exhibition" else "M2"
    cdp.eval_js(f"""
        const btnP = document.querySelector('.discovery-add-btn[data-sku="{primary_sku}"]');
        if (btnP) btnP.click();
    """)
    wait_ready(0.5)
    cdp.eval_js(f"""
        const btnM = document.querySelector('.discovery-add-btn[data-sku="{mouse_sku}"]');
        if (btnM) btnM.click();
    """)
    wait_ready(0.6)
    cdp.eval_js("""
        const input = document.getElementById('canvas-budget-input');
        input.value = '80000';
        input.dispatchEvent(new Event('change'));
    """)
    wait_ready(0.6)

    # Test Undo then Redo
    assert cdp.eval_js("return !document.getElementById('canvas-undo-btn').disabled;")
    cdp.eval_js("document.getElementById('canvas-undo-btn').click();")
    wait_ready(0.4)
    cdp.eval_js("document.getElementById('canvas-redo-btn').click();")
    wait_ready(0.4)

    # Explicitly Apply Setup to Cart (cart is empty after step 6 checkout)
    cdp.eval_js("document.getElementById('canvas-apply-cart-btn').click();")
    time.sleep(0.8)
    banner = cdp.eval_js("return document.getElementById('canvas-alert-text').textContent;")
    assert "saved to your shopping cart" in banner.lower(), f"Expected apply-to-cart confirmation banner, got: {banner}"
    badge_count = cdp.eval_js("return document.getElementById('cart-badge').textContent.trim();")
    assert badge_count == "2", f"Expected Cart badge = 2 after Canvas apply, got {badge_count!r}"

    # Verify Reset 2-step inline confirmation clears Canvas draft cleanly without clearing server Cart!
    cdp.eval_js("document.getElementById('canvas-reset-btn').click();")
    cdp.eval_js("document.getElementById('canvas-reset-confirm-btn').click();")
    wait_ready(0.5)
    assert cdp.eval_js("return document.getElementById('canvas-node-count-label').textContent.trim();") == "0 Nodes"
    check_events()
    results["7b_canvas_auth_iso_undo_apply_cart"] = "PASS"


if __name__ == "__main__":
    main()
