"""Optional Playwright smoke test for the dependency-free demo UI."""
from datetime import date
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from demo_server import DemoHTTPServer
from workflow.demo_service import DemoService
from playwright.sync_api import sync_playwright


def main():
    artifacts = ROOT / "browser-artifacts"
    artifacts.mkdir(exist_ok=True)
    with TemporaryDirectory() as folder:
        service = DemoService(Path(folder) / "demo.sqlite3", today=date(2027, 1, 15))
        service.seed()
        with DemoHTTPServer(0, service) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(headless=True)
                    page = browser.new_page(viewport={"width": 1440, "height": 1000})
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.goto(f"http://127.0.0.1:{server.server_port}/")
                    page.wait_for_function("document.querySelector('#metric-open').textContent === '2'")
                    page.screenshot(path=str(artifacts / "desktop.png"), full_page=True)
                    page.get_by_role("button", name="Extract preview").click()
                    page.wait_for_function("document.querySelector('#preview-count').textContent.includes('4 extracted')")
                    page.get_by_role("button", name="Import selected").click()
                    page.wait_for_function("document.querySelector('#metric-review').textContent === '4'")
                    page.get_by_role("button", name="Inspect Schedule supplier follow-up").click()
                    dialog = page.locator("#detail-dialog")
                    assert dialog.get_by_role("button", name="Approve for tracking").is_disabled()
                    dialog.get_by_label("Owner", exact=True).fill("Alex")
                    dialog.get_by_label("Deadline", exact=True).fill("2027-01-25")
                    dialog.get_by_role("button", name="Save metadata").click()
                    page.wait_for_function("Array.from(document.querySelectorAll('#detail-actions button')).some(b => b.textContent === 'Approve for tracking' && !b.disabled)")
                    dialog.get_by_role("button", name="Approve for tracking").click()
                    dialog.get_by_role("button", name="Mark completed").wait_for()
                    dialog.get_by_role("button", name="Mark completed").click()
                    page.wait_for_function("document.querySelector('#metric-completed').textContent === '1'")
                    page.wait_for_function("document.querySelector('#detail-kind').textContent.includes('completed')")
                    page.get_by_role("button", name="Close detail").click()
                    page.get_by_role("button", name="Reminder preview").click()
                    assert page.locator("#digest-dialog").is_visible()
                    page.get_by_role("button", name="Close reminders").click()
                    page.screenshot(path=str(artifacts / "workflow.png"), full_page=True)
                    page.set_viewport_size({"width": 390, "height": 844})
                    page.screenshot(path=str(artifacts / "mobile.png"), full_page=True)
                    assert page.evaluate("document.documentElement.scrollWidth") <= 390
                    assert not errors, errors
                    browser.close()
                    print("Browser smoke passed: preview, import, amend, approve, complete, reminders, mobile.")
            finally:
                server.shutdown()
                thread.join(timeout=2)


if __name__ == "__main__":
    main()
