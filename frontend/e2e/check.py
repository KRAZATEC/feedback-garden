"""Run from workspace root after building the frontend."""

import os
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright

from feedback_garden.api import create_app
from feedback_garden.storage import Store

with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
    db = Store(Path(td) / "test.db")
    server = uvicorn.Server(
        uvicorn.Config(create_app(db), host="127.0.0.1", port=0, log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    browser = pw.chromium.launch(
        channel=os.getenv("GARDEN_BROWSER", "msedge"), headless=True
    )
    page = browser.new_page(viewport={"width": 1440, "height": 940})
    errors = []
    page.on(
        "request",
        lambda req: (
            errors.append(req.url)
            if not req.url.startswith("http://127.0.0.1:")
            else None
        ),
    )
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(10000)

    def button(name):
        page.get_by_role("button", name=name, exact=True).click()

    try:
        assert server.started
        page.goto(f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}")
        button("Run demo")
        page.get_by_text("succeeded", exact=False).first.wait_for()
        page.locator(".node").first.click()
        button("First tick")
        page.get_by_text("Tick 0 of 30", exact=False).first.wait_for()
        button("Play or pause replay")
        page.get_by_text("Tick 1 of 30", exact=False).first.wait_for()
        button("Play or pause replay")
        button("Latest tick")
        page.get_by_text("Tick 30 of 30", exact=False).first.wait_for()
        assert db.all()[0]["tick"] == 30
        page.screenshot(path="docs/observatory.png", full_page=True)
        button("Intervention Lab")
        button("Select midpoint")
        page.get_by_role("combobox", name="Policy").select_option("popularity")
        button("Create branch")
        page.get_by_text("15 shared", exact=False).wait_for()
        with page.expect_download() as d:
            page.get_by_text("Export", exact=True).click()
        assert d.value.path().stat().st_size > 100
        page.reload()
        page.get_by_text("15 shared", exact=False).wait_for()
        button("New run")
        page.get_by_label("Users", exact=True).fill("300")
        page.get_by_label("Ticks", exact=True).fill("300")
        button("Run experiment")
        button("Pause")
        button("Resume")
        button("Cancel")
        page.get_by_text("cancelled", exact=False).first.wait_for()
        button("New run")
        page.get_by_label("Users", exact=True).fill("40")
        page.get_by_label("Ticks", exact=True).fill("30")
        page.get_by_label("Creator economy", exact=True).check()
        page.get_by_label("Credits per consumption").fill("0")
        page.get_by_label("Replacement interval").fill("15")
        button("Run experiment")
        page.get_by_text("succeeded", exact=False).first.wait_for()
        button("Evolution Timeline")
        page.get_by_text("Creator ledger").wait_for()
        page.get_by_text("16 replacement entries", exact=False).wait_for()
        page.screenshot(path="docs/economy.png", full_page=True)
        button("Intervention Lab")
        button("Select midpoint")
        page.get_by_label("Credits per consumption").fill("5")
        button("Create branch")
        page.get_by_text("15 shared", exact=False).wait_for()
        assert db.all()[0]["config"]["payout"] == 5
        for name in [
            "Exposure Atlas",
            "Evolution Timeline",
            "Research Console",
            "Settings",
            "Trade-off Studio",
            "Ecosystem Observatory",
        ]:
            button(name)
            expect(page.locator("h1")).to_have_text(name)
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not errors, errors
        print("Browser passed")
    except Exception:
        print(ascii(page.locator("body").inner_text()[:1200]), errors)
        page.screenshot(path="docs/debug.png", full_page=True)
        raise
    finally:
        browser.close()
        server.should_exit = True
        thread.join(5)
