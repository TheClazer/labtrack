"""Capture report screenshots of the running LabTrack app with headless Chrome.

    docs\\.venv\\Scripts\\python.exe docs\\reports\\src\\capture_screens.py

Needs the API on :8000 and the web app on :5173 (run.bat). Uses the seeded admin
account. Images go to docs/reports/src/screens/<name>.png; the report builders pick
them up by name and fall back to a placeholder box when one is missing.
"""
import json
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

WEB = "http://localhost:5173"
API = "http://127.0.0.1:8000"
OUT = Path(__file__).resolve().parent / "screens"
OUT.mkdir(exist_ok=True)


def api(path, token=None, body=None):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


token = api("/api/auth/login", body={"email": "admin@labtrack.test", "password": "LabTrack@2026"})["token"]
reported = api("/api/failures?status=reported&size=1", token)["items"][0]["failure_id"]
active = api("/api/failures?status=in_progress&size=1", token)["items"][0]["failure_id"]
closed = [f for f in api("/api/failures?status=closed&size=40", token)["items"] if f["repair_count"] >= 1][0]["failure_id"]
watch = api("/api/analytics/summary", token)["watchlist"][0]["equipment_id"]


def shot(page, name, el=None):
    target = page.locator(el).first if el else page
    target.screenshot(path=str(OUT / f"{name}.png"))
    print("saved", name)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5)
    page = ctx.new_page()

    # sign-in (logged out)
    page.goto(WEB)
    page.wait_for_timeout(4500)
    shot(page, "signin")

    page.evaluate(f"localStorage.setItem('labtrack.token', {json.dumps(token)})")

    page.goto(WEB + "/")
    page.wait_for_selector("text=instruments are working")
    page.wait_for_timeout(4000)
    shot(page, "dashboard")
    page.locator("text=Needs attention").first.scroll_into_view_if_needed()
    page.wait_for_timeout(800)
    shot(page, "alerts", "xpath=//h2[text()='Needs attention']/ancestor::div[contains(@class,'grid')][1]")
    page.locator("text=Straight from the database").first.scroll_into_view_if_needed()
    page.wait_for_timeout(6000)
    shot(page, "audit_console", "xpath=//h2[text()='Straight from the database']/ancestor::section[1]")

    # report a fault with the live NLP preview
    page.goto(WEB + "/report")
    page.wait_for_selector("text=Laboratory")
    page.select_option("select >> nth=0", label="Computer Networks Lab")
    page.wait_for_timeout(1200)
    page.select_option("select >> nth=1", index=1)
    page.fill("textarea", "The monitor keeps flickering and the CPU fan makes a grinding noise, then the PC shuts down")
    page.wait_for_selector("text=Looks like")
    page.wait_for_timeout(1500)
    shot(page, "report")

    # fault detail (closed fault with full history)
    page.goto(WEB + f"/faults/{closed}")
    page.wait_for_selector("text=Audit trail")
    page.wait_for_timeout(1500)
    shot(page, "fault_detail")

    # assign technician dialog
    page.goto(WEB + f"/faults/{reported}")
    page.click("text=Assign technician")
    page.wait_for_selector("[role=dialog] >> text=In-house")
    page.wait_for_timeout(800)
    page.locator("[role=dialog] input[type=radio]").first.check()
    shot(page, "assign")

    # complete repair dialog with parts
    page.goto(WEB + f"/faults/{active}")
    page.click("text=Record repair")
    page.wait_for_selector("[role=dialog] >> text=Spare parts used")
    page.fill("[role=dialog] textarea", "Replaced the faulty SMPS and ran a 30-minute burn-in test")
    page.click("[role=dialog] >> text=Add a part")
    page.locator("[role=dialog] select").nth(1).select_option(index=1)
    page.fill("[role=dialog] input[type=number] >> nth=1", "250")
    page.wait_for_timeout(500)
    shot(page, "complete", "[role=dialog]")

    # equipment detail
    page.goto(WEB + f"/equipment/{watch}")
    page.wait_for_selector("text=Repair history")
    page.wait_for_timeout(1500)
    shot(page, "equipment")

    # admin
    page.goto(WEB + "/admin")
    page.wait_for_selector("text=Records")
    page.wait_for_timeout(2500)
    shot(page, "admin")

    # database explorer
    page.goto(WEB + "/database")
    page.wait_for_selector("text=Relationships from the ER model")
    page.wait_for_timeout(2500)
    shot(page, "database")

    # query lab
    page.goto(WEB + "/query-lab")
    page.click("text=Mean time between failures per equipment")
    page.wait_for_selector("text=rows in set")
    page.wait_for_timeout(2500)
    shot(page, "querylab")

    # integrity rules (rolled back, nothing saved)
    page.goto(WEB + "/rules")
    page.click("text=Run every test")
    page.wait_for_selector("text=rules held")
    page.wait_for_timeout(9000)
    shot(page, "rules")

    browser.close()
