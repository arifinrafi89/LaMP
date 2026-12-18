"""The proposal's screenshots (P1, P2, P4, P6, P8), taken from the real app.

The web build runs on a phone-sized screen (360 x 800 at 3x, so 1080 x 2400) against a local server in
test mode: the Applink mock (code 123456, nothing sent or charged), recorded AI answers and the demo shop
(Green Life Pharmacy, made up) moved 8 weeks, to the week the demo film shows ("Short ৳19,000 on
Mon 21 Dec"). Every screen is reached the way an owner reaches it: taps on the app, the mock's code,
the family's texts on the drawn phone.

Needs what video/README.md's step 2 needs (the web build, .phone-test/venv, playwright), then:

    python scripts/proposal_screenshots.py      # -> docs/proposal/screenshots/*.png
"""

import argparse
import asyncio
import functools
import http.server
import json
import os
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "video"))
import record_appquest as rec  # noqa: E402  (the film's server, sign-in and touch helpers)
from playwright.async_api import async_playwright  # noqa: E402

OUT = ROOT / "docs" / "proposal" / "screenshots"
VIEW = {"width": 360, "height": 800}
SCALE = 3
WEEKS = 8
CARD = "GL-7KQM-4XPA"


class Shots(rec.Take):
    """The film's touch helpers on a 360-wide phone, with no screencast."""

    def __init__(self, page):
        self.page, self.name = page, "screenshots"
        self.frames, self.marks, self.taps, self.drags = [], [], [], []
        self.cdp = None

    async def tab(self, name: str, wait: int = 1500) -> None:
        i = list(self.TABS).index(name)
        await self.tap(VIEW["width"] * (2 * i + 1) / 10, VIEW["height"] - 32, wait)

    async def open_item(self, label: str, wait: int = 1500, exact: bool = False) -> None:
        """Tap a More-menu item, scrolling to it: on a 800-high screen the lower items sit below the fold."""
        for dy in [0, -300, -300, -300, 300, 300, 300, 300, 300]:
            if dy:
                await self.drag(dy, x=180, y0=520 if dy < 0 else 220, wait=600, fling=False)
            try:
                x, y, *_ = await self.find(label, 1200, exact)
            except SystemExit:
                continue
            await self.tap(x, y, wait)
            return
        raise SystemExit(f"can't reach {label!r} in the More menu")

    async def more_root(self) -> None:
        """The More menu itself. The tab keeps its own stack, and a tap on the open tab pops it to the menu;
        "SMS phone" shows only there (the Plus page also says "LaMP Plus")."""
        for _ in range(3):
            await self.tab("More", 1000)
            try:
                await self.find("SMS phone", 1500)
                return
            except SystemExit:
                continue
        raise SystemExit("can't reach the More menu")

    async def snap(self, file: str) -> None:
        await self.page.wait_for_timeout(1500)  # let fades and the last fetch settle
        await self.page.screenshot(path=OUT / file)
        print(f"   {file}")


def serve_web(web: Path) -> None:
    """The web build, with every unknown path answered by index.html: the family card is /me/<code>."""
    class App(http.server.SimpleHTTPRequestHandler):
        def send_head(self):
            if not (web / self.path.split("?")[0].lstrip("/")).exists():
                self.path = "/index.html"
            return super().send_head()

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def log_message(self, *_):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", rec.WEB_PORT), functools.partial(App, directory=str(web)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()


def family_texts(server: rec.Server, text: str) -> None:
    """The family texts 21213 from the drawn phone (the demo's own endpoint, as the phone's Send does)."""
    req = urllib.request.Request(f"{rec.API}/demo/sms", data=json.dumps({"text": text}).encode(), method="POST",
                                 headers={"content-type": "application/json",
                                          "authorization": f"Bearer {server.token()}"})
    urllib.request.urlopen(req, timeout=10).close()


async def phone(browser):
    ctx = await browser.new_context(viewport=VIEW, device_scale_factor=SCALE, is_mobile=True, has_touch=True,
                                    locale="en-GB", timezone_id="Asia/Dhaka")
    return await ctx.new_page()


async def start(page, path: str = "") -> None:
    await page.goto(rec.APP + path)
    await page.wait_for_timeout(5000)
    await page.evaluate("() => { const p = document.querySelector('flt-semantics-placeholder'); if (p) p.click(); }")
    await page.wait_for_timeout(800)


async def owner(browser, server: rec.Server) -> None:
    page = await phone(browser)
    photo = rec.BILL.read_bytes()

    async def bill(route, request):
        # The app turns the photo upright and re-encodes it, which would miss the recorded reading:
        # send the original file, as the film does.
        if request.method != "POST" or not request.url.endswith("/captures"):
            return await route.continue_()
        b = "lampshot" + str(int(time.time() * 1000))
        body = (f'--{b}\r\nContent-Disposition: form-data; name="kind"\r\n\r\ninvoice\r\n'
                f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="bill.jpg"\r\n'
                f'Content-Type: image/jpeg\r\n\r\n').encode() + photo + f'\r\n--{b}--\r\n'.encode()
        headers = {k: v for k, v in request.headers.items() if k.lower() not in ("content-type", "content-length")}
        headers["content-type"] = f"multipart/form-data; boundary={b}"
        await route.continue_(post_data=body, headers=headers)

    await page.route("**/captures", bill)
    await start(page)
    t = Shots(page)
    await rec.open_demo(t)

    # LaMP Plus, with the mock's code.
    await t.more_root()
    await t.open_item("LaMP Plus")
    await t.find("Agree", exact=True)
    await t.snap("plus.png")
    await t.tap_on("Agree", 1500, exact=True)
    x, _, top, _ = await t.find("Start LaMP Plus")
    await t.tap(x, top - 55, 400)
    await t.type("123456", 60, 300)
    await t.tap_on("Start LaMP Plus", 300)
    await t.find("Stop LaMP Plus")

    # 1. Today.
    await t.tab("Today", 2500)
    await t.snap("p4-1-today.png")

    # Cash and Stock.
    await t.more_root()
    await t.open_item("Cash", 2500, exact=True)
    await t.snap("cash.png")
    await t.more_root()
    await t.open_item("Stock", 2500, exact=True)
    await t.snap("stock.png")

    # 3. Plan, then its steps waiting in Approvals (none approved).
    await t.more_root()
    await t.open_item("Plan", 2000, exact=True)
    await t.find("Send to Approvals")
    await t.snap("p4-3-plan.png")
    await t.tap_on("Send to Approvals", 1800)
    await t.find("Approve", exact=True)
    await t.snap("approvals.png")

    # The credit record: before, and once the BDT 10 is paid (the mock's code; nothing is charged).
    await t.more_root()
    await t.open_item("Credit record")
    await t.find("Get my record")
    await t.snap("credit-record.png")
    await t.tap_on("Get my record", 1500)
    x, y, *_ = await t.find("Pay BDT 10")
    await t.tap(x, y - 58, 400)
    await t.type("123456", 60, 300)
    await t.tap_on("Pay BDT 10", 200)
    await t.find("Make the link")
    await t.snap("credit-record-paid.png")

    # The family joins from the drawn phone; the owner sets 4 weekly parts; the family asks its balance.
    await t.more_root()
    await t.open_item("SMS phone")
    await t.find("WXYZ")
    await t.tap_on("LAMP GL7KQM4XPA", 1200)
    before = await t.count("৳")
    await t.tap_on("Send", 0, exact=True)
    await t.wait_more("৳", before)  # the card SMS
    seen = await t.count("৳")
    await t.tab("Customers", 1500)
    await t.tap_on("Customer 003", 1500)
    await t.tap_on("Set a plan", 1200)
    await t.tap_on("4 weekly parts", 900)
    await t.tap_on("Save plan", 1500)
    await t.tab("More", 800)
    await t.find("WXYZ")
    await t.wait_more("৳", seen, 20000)  # the plan SMS, from the job loop
    seen = await t.count("৳")
    family_texts(server, "LAMP")
    await t.wait_more("৳", seen, 20000)  # the balance SMS
    await t.snap("p4-6-sms-phone.png")

    # 4. Customers: Customer 003 on its plan, SMS on.
    await t.tab("Customers", 800)
    await t.tab("Customers", 2000)  # a second tap returns the tab to its list
    await t.find("Customer 003")
    await t.snap("p4-4-customers.png")

    # 2. Scan: a supplier bill read and checked, before it is saved.
    await t.tab("Scan", 1500)
    x, y, *_ = await t.find("Take a photo")
    async with page.expect_file_chooser() as chooser:
        await t.tap(x, y, 0)
    await (await chooser.value).set_files(str(rec.BILL))
    await t.find("Send", exact=True)
    await t.tap_on("Send", 300, exact=True)
    await t.find("check", 20000)  # "Everything is checked" or "n things to check"
    await t.snap("p4-2-scan.png")
    await page.context.close()


async def sign_in(browser) -> None:
    """Sign-in with a Banglalink number and Applink's code (the mock's; nothing is sent)."""
    page = await phone(browser)
    await start(page)
    t = Shots(page)
    await t.snap("welcome.png")
    await t.tap_on("I agree", 700)
    await t.tap_on("Continue with my Banglalink number", 1300)
    x, _, top, _ = await t.find("Send code")
    await t.tap(x, top - 60, 500)
    await t.type(rec.OTP_NUMBER, 60, 400)
    await t.snap("signin-number.png")
    await t.tap_on("Send code", 1500)
    x, _, top, _ = await t.find("Continue")
    await t.tap(x, top - 60, 400)
    await t.type("12345", 60, 300)
    await t.snap("signin-code.png")
    await page.context.close()


async def family(browser) -> None:
    """5. The family's web card, opened with no sign-in, as a family opens it."""
    page = await phone(browser)
    await start(page, f"me/{CARD}")
    t = Shots(page)
    await t.find("৳", 15000)
    await t.snap("p4-5-family-card.png")
    await page.context.close()


def bill_images() -> None:
    """The test bill the Scan screen reads (eval/images/e01_invoice.jpg): as a photo for P3 and on a
    phone-sized card for P2's row of screens. Pillow is imported here, as only this needs it."""
    from PIL import Image

    bill = Image.open(ROOT / "eval" / "images" / "e01_invoice.jpg").convert("RGB")
    small = bill.copy()
    small.thumbnail((900, 1200))
    small.save(OUT / "bill-photo.jpg", quality=88)
    card = Image.new("RGB", (1080, 2400), (244, 246, 245))
    bill.thumbnail((1000, 1400))
    card.paste(bill, ((1080 - bill.width) // 2, (2400 - bill.height) // 2 - 120))
    card.save(OUT / "bill-phone.png")


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--web", type=Path, default=ROOT / "mobile" / "build" / "web")
    ap.add_argument("--backend-python", type=Path, default=ROOT / ".phone-test" / "venv" / "bin" / "python")
    a = ap.parse_args()
    bill_images()
    if rec.API not in (a.web / "main.dart.js").read_text(errors="ignore"):
        raise SystemExit(f"Build the web app for {rec.API} first: see video/README.md, step 2")
    serve_web(a.web)
    server = rec.Server(Path(os.path.abspath(a.backend_python)), WEEKS)  # abspath: keep the venv's link
    server.start()
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            await owner(browser, server)
            await family(browser)
            await sign_in(browser)
            await browser.close()
    finally:
        server.stop()


if __name__ == "__main__":
    asyncio.run(main())
