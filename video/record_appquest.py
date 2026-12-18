"""Record the app's takes for the AppQuest demo film (video/README.md).

    python video/record_appquest.py            all three sessions: otp, main, scan
    python video/record_appquest.py otp scan   only these

Each session is one continuous screen recording of the app (a release web build at 390x844,
2x) driven by touch, like a phone. It saves into video/takes/<session>/:
  frames/000001.jpg ...   Chrome's screencast frames (a frame only when the screen changes)
  take.json               each frame's time, the scene marks, the taps and the scrolls

Test mode only: a local server with the Applink mock (every code is 123456; nothing is sent
or charged), recorded AI answers (no OpenAI calls) and the demo shop's test data, moved to
the current week (seed.weeks_towards) so its dates read as this week's. Nothing here calls
Applink or OpenAI, and nothing listens beyond 127.0.0.1.

Needs: the backend's Python (`.phone-test/venv`, made by scripts/phone-test/start-server.sh),
a web build pointed at the recording server (see README), and Playwright with Chromium.
"""
import argparse
import asyncio
import base64
import functools
import http.server
import json
import os
import shutil
import signal
import sqlite3
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
VIDEO = ROOT / "video"
WORK = VIDEO / ".work"
TAKES = VIDEO / "takes"
API_PORT, WEB_PORT = 8010, 8090
API = f"http://127.0.0.1:{API_PORT}/api/v1"
APP = f"http://127.0.0.1:{WEB_PORT}/"
DEMO_CODE = "rec-demo"
BILL = ROOT / "eval" / "images" / "e01_invoice.jpg"  # its reading is in eval/replay/extraction
OTP_NUMBER = "01999990025"  # made up; the mock takes any ending from 20 to 99 the normal way
VIEW = {"width": 390, "height": 844}

RESHIFT = """
from app.db import models as m
from app.db.reseed import wipe_shop
from app.db.seed import SEED_DIR, _read, fill, weeks_towards
from app.db.session import SessionLocal
from app.engines.common import dhaka_today
import os
w = int(os.environ.get("RESHIFT_WEEKS") or weeks_towards(dhaka_today()))
with SessionLocal() as db:
    seed = _read(SEED_DIR / "green_life.json", w)
    p = seed["pharmacy"]; ph = db.get(m.Pharmacy, p["id"])
    wipe_shop(db, p["id"])
    ph.name, ph.city, ph.cash_on_hand, ph.settings = p["name"], p["city"], p["cash_on_hand"], p["settings"]
    ph.card_prefix, ph.setup_complete, ph.deleted_at = p.get("card_prefix", "GL"), True, None
    db.flush()
    fill(db, seed, p["id"], True, w)
    db.commit()
print(w)
"""


# --------------------------------------------------------------------------- the server

class Server:
    """The recording server: fresh SQLite database, demo shop shifted to this week."""

    def __init__(self, python: Path, weeks: int | None = None):
        self.python, self.proc = python, None
        self.db = WORK / "lamp.db"
        self.env = os.environ | ({"RESHIFT_WEEKS": str(weeks)} if weeks else {}) | {
            "DATABASE_URL": f"sqlite:///{self.db}", "DEV_MODE": "true", "APPLINK_MODE": "mock",
            "LLM_MODE": "replay", "DEMO_ENABLED": "true", "DEMO_CODE": DEMO_CODE,
            "DEMO_RESET_WITH_CAPTURES": "true", "CORS_ORIGINS": f"http://127.0.0.1:{WEB_PORT}",
        }

    def start(self) -> None:
        WORK.mkdir(parents=True, exist_ok=True)
        self.db.unlink(missing_ok=True)
        backend = ROOT / "backend"
        subprocess.run([self.python, "-m", "alembic", "upgrade", "heads"], cwd=backend, env=self.env,
                       check=True, capture_output=True)
        log = open(WORK / "server.log", "w")
        self.proc = subprocess.Popen([self.python, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                                      "--port", str(API_PORT)], cwd=backend, env=self.env, stdout=log,
                                     stderr=subprocess.STDOUT, start_new_session=True)
        _wait(lambda: _get(f"{API}/health") is not None, 40, "the server to start")
        # Its first job tick re-seeds the demo shop unshifted (demo.reseed, 03:00 catch-up);
        # wait for that, then move the shop to this week.
        _wait(self._reseeded, 40, "the start-up demo reseed")
        out = subprocess.run([self.python, "-c", RESHIFT], cwd=backend, env=self.env, check=True,
                             capture_output=True, text=True)
        print(f"   demo shop moved {out.stdout.strip()} weeks; Today: {self.today()['next_problem']}")

    def _reseeded(self) -> bool:
        try:
            with sqlite3.connect(self.db) as c:
                return c.execute("select count(*) from job where kind='demo.reseed' and status='done'").fetchone()[0] > 0
        except sqlite3.Error:
            return False

    def token(self) -> str:
        req = urllib.request.Request(f"{API}/auth/demo", data=json.dumps({"demo_code": DEMO_CODE}).encode(),
                                     headers={"content-type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.load(r)["access_token"]

    def today(self) -> dict:
        req = urllib.request.Request(f"{API}/pharmacies/green-life/today",
                                     headers={"Authorization": f"Bearer {self.token()}"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.load(r)

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGTERM)
            self.proc.wait(10)


def _get(url: str):
    try:
        with urllib.request.urlopen(url, timeout=3) as r:
            return r.read()
    except OSError:
        return None


def _wait(ok, seconds: float, what: str) -> None:
    end = time.time() + seconds
    while time.time() < end:
        if ok():
            return
        time.sleep(0.5)
    raise SystemExit(f"Timed out waiting for {what}")


def serve_web(web: Path) -> None:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def log_message(self, *_):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", WEB_PORT), functools.partial(Quiet, directory=str(web)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()


# --------------------------------------------------------------------------- one take

class Take:
    """A continuous screencast of one page, with marks, taps and scrolls on one clock."""

    def __init__(self, page, name: str):
        self.page, self.name = page, name
        self.dir = TAKES / name
        shutil.rmtree(self.dir, ignore_errors=True)
        (self.dir / "frames").mkdir(parents=True)
        self.frames, self.marks, self.taps, self.drags = [], [], [], []
        self.cdp = None

    async def _session(self):
        if self.cdp is None:
            self.cdp = await self.page.context.new_cdp_session(self.page)
            self.cdp.on("Page.screencastFrame", self._frame)
        return self.cdp

    async def start(self) -> None:
        await self._session()
        await self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 90, "everyNthFrame": 1,
                                                    "maxWidth": VIEW["width"] * 2, "maxHeight": VIEW["height"] * 2})
        await self.page.wait_for_timeout(400)

    def _frame(self, ev) -> None:
        n = len(self.frames) + 1
        (self.dir / "frames" / f"{n:06d}.jpg").write_bytes(base64.b64decode(ev["data"]))
        self.frames.append(ev["metadata"]["timestamp"])
        asyncio.ensure_future(self.cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]}))

    def mark(self, scene: str) -> None:
        self.marks.append({"scene": scene, "t": time.time()})
        print(f"   · {self.name}: {scene}")

    async def stop(self) -> None:
        await self.page.wait_for_timeout(300)
        await self.cdp.send("Page.stopScreencast")
        (self.dir / "take.json").write_text(json.dumps(
            {"name": self.name, "view": VIEW, "frames": self.frames, "marks": self.marks, "taps": self.taps,
             "drags": self.drags}, indent=1))
        span = self.frames[-1] - self.frames[0] if len(self.frames) > 1 else 0
        print(f"   {self.name}: {len(self.frames)} frames over {span:.1f} s")

    # ---- touch, like a finger on a phone

    async def _touch(self, kind: str, x: float, y: float) -> None:
        points = [] if kind == "touchEnd" else [{"x": x, "y": y, "radiusX": 6, "radiusY": 6, "force": 1}]
        await (await self._session()).send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": points})

    async def tap(self, x: float, y: float, wait: int = 900) -> None:
        self.taps.append({"t": time.time(), "x": x, "y": y})
        await self._touch("touchStart", x, y)
        await self.page.wait_for_timeout(70)
        await self._touch("touchEnd", x, y)
        await self.page.wait_for_timeout(wait)

    async def drag(self, dy: float, x: float = 200, y0: float = 600, ms: int = 450, wait: int = 900,
                   fling: bool = True) -> None:
        """A finger drag: dy < 0 scrolls the page down (the finger moves up). With fling=False the finger
        rests before it lifts, so the page stops where the finger left it instead of coasting on."""
        self.drags.append({"t": time.time(), "x": x, "y0": y0, "dy": dy, "ms": ms})
        steps = max(8, ms // 16)
        await self._touch("touchStart", x, y0)
        for i in range(1, steps + 1):
            f = i / steps
            await self._touch("touchMove", x, y0 + dy * (1 - (1 - f) ** 2))
            await self.page.wait_for_timeout(ms / steps)
        if not fling:
            await self.page.wait_for_timeout(150)  # Flutter reads a resting finger as no velocity
        await self._touch("touchEnd", x, y0 + dy)
        await self.page.wait_for_timeout(wait)

    async def type(self, text: str, delay: int = 110, wait: int = 500) -> None:
        await self.page.keyboard.type(text, delay=delay)
        await self.page.wait_for_timeout(wait)

    async def hold(self, ms: int) -> None:
        await self.page.wait_for_timeout(ms)

    # ---- finding things through Flutter's semantics tree

    async def find(self, label: str, timeout: int = 8000, exact: bool = False):
        """The centre of the on-screen semantics node whose label or text contains `label` (or is exactly
        `label`). Of several, the one with the shortest label: the button "Start LaMP Plus", not a line
        that mentions it."""
        js = """([label, exact]) => {
            const vis = (r) => r.width > 0 && r.height > 0 && r.y + r.height / 2 > 0 && r.y + r.height / 2 < innerHeight;
            let best = null, bestLen = Infinity;
            for (const e of document.querySelectorAll('flt-semantics')) {
                // A node's own text (a heading's sits in a child <h2>), not its child nodes' text.
                const lab = ((e.getAttribute('aria-label') || '') + ' ' + (e.querySelector('flt-semantics') ? '' : e.textContent || '')).trim();
                const r = e.getBoundingClientRect();
                const hit = exact ? lab.toLowerCase() === label.toLowerCase() : lab.toLowerCase().includes(label.toLowerCase());
                if (hit && vis(r) && lab.length < bestLen) {
                    best = [r.x + r.width / 2, r.y + r.height / 2, r.y, r.height]; bestLen = lab.length;
                }
            }
            return best; }"""
        end = time.time() + timeout / 1000
        while time.time() < end:
            await self.page.evaluate("() => { const p = document.querySelector('flt-semantics-placeholder'); if (p) p.click(); }")
            hit = await self.page.evaluate(js, [label, exact])
            if hit:
                return hit
            await self.page.wait_for_timeout(250)
        raise SystemExit(f"{self.name}: can't find {label!r} on screen")

    async def count(self, needle: str) -> int:
        """How many times `needle` is on screen, in every node's own text: the drawn phone's thread is one
        node, so each new SMS with an amount adds a "৳" to it."""
        return await self.page.evaluate("""(n) => [...document.querySelectorAll('flt-semantics')]
            .filter(e => !e.querySelector('flt-semantics'))
            .map(e => ((e.getAttribute('aria-label') || '') + ' ' + (e.textContent || '')).split(n).length - 1)
            .reduce((a, b) => a + b, 0)""", needle)

    async def wait_more(self, needle: str, before: int, timeout: int = 15000) -> None:
        """Wait until `needle` is on screen more often than `before` times: a new SMS has arrived."""
        end = time.time() + timeout / 1000
        while time.time() < end:
            if await self.count(needle) > before:
                return
            await self.page.wait_for_timeout(120)
        raise SystemExit(f"{self.name}: no new {needle!r} on screen")

    async def tap_on(self, label: str, wait: int = 900, dy: float = 0, exact: bool = False) -> None:
        x, y, *_ = await self.find(label, exact=exact)
        await self.tap(x, y + dy, wait)

    TABS = {"Today": 39, "Scan": 117, "Customers": 195, "Ask": 273, "More": 351}

    async def tab(self, name: str, wait: int = 1500) -> None:
        await self.tap(self.TABS[name], 812, wait)


async def new_page(browser):
    ctx = await browser.new_context(viewport=VIEW, device_scale_factor=2, is_mobile=True, has_touch=True,
                                    locale="en-GB", timezone_id="Asia/Dhaka")
    page = await ctx.new_page()
    await page.goto(APP)
    await page.wait_for_timeout(5000)
    await page.evaluate("() => { const p = document.querySelector('flt-semantics-placeholder'); if (p) p.click(); }")
    await page.wait_for_timeout(800)
    return page


async def open_demo(t: Take) -> None:
    """Welcome → terms → Open the demo shop → code → Today (off camera)."""
    await t.tap_on("I agree", 500)
    await t.tap_on("Open the demo shop", 1200)
    x, _, top, h = await t.find("Open it")
    await t.tap(x, top - 50, 500)  # the code field sits just above the button
    await t.type(DEMO_CODE, 40)
    await t.tap_on("Open it", 4000)
    await t.find("Customers")  # the tab bar: the shop is open
    await t.hold(1500)


async def to_more_root(t: Take) -> None:
    """The More tab keeps its own stack: tap it until its menu shows."""
    for _ in range(3):
        await t.tab("More", 1000)
        try:
            await t.find("LaMP Plus", 1500)
            return
        except SystemExit:
            continue
    raise SystemExit("can't reach the More menu")


# --------------------------------------------------------------------------- the sessions

async def session_otp(browser, server: Server) -> None:
    page = await new_page(browser)
    t = Take(page, "otp")
    await t.start()
    t.mark("intro")
    await t.hold(3500)
    t.mark("otp")
    await t.tap_on("I agree", 700)
    await t.tap_on("Continue with my Banglalink number", 1300)
    x, _, top, _ = await t.find("Send code")
    await t.tap(x, top - 60, 500)
    t.mark("number")
    await t.type(OTP_NUMBER, 90, 400)
    await t.tap_on("Send code", 1500)
    x, _, top, _ = await t.find("Continue")
    await t.tap(x, top - 60, 400)
    t.mark("code")
    await t.type("123456", 150, 0)  # the sixth digit sends it
    await t.find("Name your shop")  # a new number: the shop's set-up opens
    t.mark("opened")
    await t.hold(2500)
    t.mark("end")
    await t.stop()
    await page.context.close()


async def session_main(browser, server: Server) -> None:
    """Today, Plus, Plan + Approvals, the credit record, Families, the close. Each section's own
    marks are the moments the voice names; make_appquest.py pins them to those words."""
    page = await new_page(browser)
    t = Take(page, "main")
    await open_demo(t)
    await t.start()

    t.mark("today")
    await t.hold(2500)
    await t.drag(-380, wait=1200)
    await t.drag(380, wait=1000)
    t.mark("today_settled")
    await t.hold(3000)

    t.mark("plus_nav")
    await to_more_root(t)
    await t.tap_on("LaMP Plus", 1500)
    await t.find("Agree", exact=True)
    t.mark("plus")
    await t.hold(2000)
    t.mark("agree")
    await t.tap_on("Agree", 1500, exact=True)
    x, _, top, _ = await t.find("Start LaMP Plus")
    await t.tap(x, top - 55, 400)
    await t.type("123456", 90, 300)
    await t.tap_on("Start LaMP Plus", 300)
    await t.find("Stop LaMP Plus")
    t.mark("plus_on")
    await t.hold(2000)

    t.mark("plan_nav")
    await to_more_root(t)
    await t.tap_on("Plan", 2000, exact=True)
    await t.find("Send to Approvals")
    t.mark("plan")
    await t.hold(3000)
    t.mark("steps")
    await t.drag(-300, wait=1500)
    await t.hold(1500)
    t.mark("send")
    await t.tap_on("Send to Approvals", 1800)
    await t.find("Approve", exact=True)
    await t.hold(1000)
    # The lower card (order fewer) first: approving Supplier A's days opens the message sheet.
    ys = await page.evaluate("""() => [...document.querySelectorAll('flt-semantics')]
        .filter(e => (e.getAttribute('aria-label') || e.textContent || '').trim() === 'Approve')
        .map(e => { const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })""")
    x, y = max(ys, key=lambda p: p[1])
    t.mark("approve1")
    await t.tap(x, y, 1500)
    x, y, *_ = await t.find("Approve", exact=True)
    t.mark("approve2")
    await t.tap(x, y, 600)
    await t.find("Share", exact=True)  # the drafted request to Supplier A
    await t.hold(1200)
    await t.tap_on("Back", 800, exact=True)
    t.mark("plan_today")
    await t.tab("Today", 2000)
    await t.hold(2500)

    t.mark("caas_nav")
    await to_more_root(t)
    await t.tap_on("Credit record", 1500)
    await t.find("Get my record")
    t.mark("caas")
    await t.hold(2500)
    t.mark("buy")
    await t.tap_on("Get my record", 1500)
    x, y, *_ = await t.find("Pay BDT 10")
    await t.tap(x, y - 58, 400)  # the code field sits just above the button
    await t.type("123456", 90, 300)
    t.mark("pay")
    await t.tap_on("Pay BDT 10", 200)
    await t.find("Make the link")
    t.mark("paid")
    await t.hold(2500)

    t.mark("families_nav")
    await to_more_root(t)
    await t.tap_on("SMS phone", 1500)
    await t.find("WXYZ")  # the drawn phone's keypad
    t.mark("families")
    await t.hold(2500)
    t.mark("fill")
    await t.tap_on("LAMP GL7KQM4XPA", 1500)
    before = await t.count("৳")
    t.mark("sms_send")
    await t.tap_on("Send", 0, exact=True)
    await t.wait_more("৳", before)  # the card SMS, in Bangla
    t.mark("card_sms")
    seen = await t.count("৳")
    await t.hold(2000)
    t.mark("customers")
    await t.tab("Customers", 1500)
    await t.tap_on("Customer 003", 1500)
    await t.tap_on("Set a plan", 1200)
    t.mark("four")
    await t.tap_on("4 weekly parts", 900)
    t.mark("save_plan")
    await t.tap_on("Save plan", 1500)
    t.mark("phone_back")
    await t.tab("More", 600)  # back to the drawn phone, where the plan SMS arrives
    await t.find("WXYZ")
    await t.wait_more("৳", seen, 20000)  # from the job loop, every 5 s (it may be there already)
    t.mark("plan_sms")
    await t.hold(5000)

    t.mark("close_nav")
    await t.tab("Today", 2000)
    t.mark("close")
    await t.hold(5000)
    t.mark("end")
    await t.stop()
    await page.context.close()


async def session_scan(browser, server: Server) -> None:
    page = await new_page(browser)
    photo = BILL.read_bytes()

    async def swap(route, request):
        # The app turns the photo upright and re-encodes it, so its bytes would miss the
        # recorded reading. Send the original file instead, after a short read-like pause.
        if request.method != "POST" or not request.url.endswith("/captures"):
            return await route.continue_()
        b = "lampvideo" + str(int(time.time() * 1000))
        body = (f'--{b}\r\nContent-Disposition: form-data; name="kind"\r\n\r\ninvoice\r\n'
                f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="bill.jpg"\r\n'
                f'Content-Type: image/jpeg\r\n\r\n').encode() + photo + f'\r\n--{b}--\r\n'.encode()
        headers = {k: v for k, v in request.headers.items() if k.lower() not in ("content-type", "content-length")}
        headers["content-type"] = f"multipart/form-data; boundary={b}"
        await asyncio.sleep(1.2)
        await route.continue_(post_data=body, headers=headers)

    await page.route("**/captures", swap)
    t = Take(page, "scan")
    await open_demo(t)
    await t.start()
    t.mark("scan")
    await t.hold(3000)
    t.mark("scan_tab")
    await t.tab("Scan", 1500)
    x, y, *_ = await t.find("Take a photo")
    async with page.expect_file_chooser() as chooser:
        t.mark("photo")
        await t.tap(x, y, 0)
    await t.hold(700)
    await (await chooser.value).set_files(str(BILL))
    await t.find("Send", exact=True)
    await t.hold(1200)
    t.mark("reading")
    await t.tap_on("Send", 300, exact=True)
    await t.find("check", 20000)  # the rows: "Everything is checked" or "n things to check"
    t.mark("rows")
    await t.hold(1500)
    for _ in range(10):
        try:
            await t.find("Save this bill", 300)
            break
        except SystemExit:
            await t.drag(-900, y0=720, ms=480, wait=500, fling=False)
    await t.hold(600)
    t.mark("save")
    await t.tap_on("Save this bill", 300)
    await t.find("Bill saved")
    await t.hold(2500)
    t.mark("end")
    await t.stop()
    await page.context.close()


SESSIONS = {"otp": session_otp, "main": session_main, "scan": session_scan}


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("sessions", nargs="*", default=list(SESSIONS), choices=list(SESSIONS))
    ap.add_argument("--web", type=Path, default=ROOT / "mobile" / "build" / "web")
    ap.add_argument("--backend-python", type=Path, default=ROOT / ".phone-test" / "venv" / "bin" / "python")
    ap.add_argument("--weeks", type=int, help="move the demo shop this many weeks (default: to this week). "
                    "The voice says 21 December: that is 8 weeks from the seed's 16 Oct")
    a = ap.parse_args()
    if not (a.web / "main.dart.js").exists():
        raise SystemExit(f"No web build in {a.web}. Build one: see video/README.md")
    if API not in (a.web / "main.dart.js").read_text(errors="ignore"):
        raise SystemExit(f"The web build doesn't talk to {API}: build it with --dart-define=LAMP_API_URL={API}")
    serve_web(a.web)
    async with async_playwright() as p:
        # Sharp 2x frames: the screencast is in device pixels only with a forced scale.
        browser = await p.chromium.launch(args=["--force-device-scale-factor=2"])
        for name in a.sessions:
            print(f"== {name}")
            server = Server(a.backend_python, a.weeks)
            server.start()
            try:
                await SESSIONS[name](browser, server)
            finally:
                server.stop()
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
