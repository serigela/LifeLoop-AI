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
from playwright.sync_api import expect, sync_playwright


def main():
    artifacts = ROOT / "browser-artifacts"
    artifacts.mkdir(exist_ok=True)
    with TemporaryDirectory() as folder:
        service = DemoService(Path(folder) / "demo.sqlite3", today=date(2027, 1, 15), disposable=True)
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
                    expect(page.locator("#metric-open")).to_have_text("2")
                    page.screenshot(path=str(artifacts / "desktop.png"), full_page=True)
                    page.get_by_role("button", name="Extract preview").click()
                    expect(page.locator("#preview-count")).to_contain_text("4 extracted")
                    # Editing notes invalidates the prior preview.
                    page.locator("#notes").fill("TASK: Changed")
                    expect(page.locator("#preview-region")).to_be_hidden()
                    page.get_by_role("button", name="Load sample").click()
                    page.get_by_role("button", name="Extract preview").click()
                    expect(page.locator("#preview-count")).to_contain_text("4 extracted")
                    expect(page.locator("#preview-items")).to_contain_text("Source:")
                    page.get_by_role("button", name="Clear selection").click()
                    expect(page.locator("#import-button")).to_be_disabled()
                    page.get_by_role("button", name="Select all").click()
                    page.locator("#preview-items input").last.uncheck()
                    expect(page.locator("#preview-count")).to_contain_text("3 selected")
                    page.get_by_role("button", name="Import selected").click()
                    expect(page.locator("#global-message")).to_contain_text("3 created")
                    page.get_by_role("button", name="Select all").click()
                    page.get_by_role("button", name="Import selected").click()
                    expect(page.locator("#global-message")).to_contain_text("1 created · 3 already existed")
                    expect(page.locator("#metric-review")).to_have_text("4")
                    page.get_by_role("button", name="Import selected").click()
                    expect(page.locator("#global-message")).to_contain_text("0 created · 4 already existed")
                    page.locator("#search").fill("no-matching-synthetic-record")
                    expect(page.locator("#items")).to_contain_text("No matching work items")
                    page.locator("#search").fill("supplier schedule")
                    expect(page.locator("#queue-count")).to_have_text("1 of 8 records")
                    page.locator("#search").clear()
                    page.locator("#meeting-filter").select_option("vendor-planning")
                    page.locator("#kind-filter").select_option("decision")
                    expect(page.locator("#queue-count")).to_have_text("1 of 8 records")
                    with page.expect_download() as handoff:
                        page.get_by_role("link", name="Handoff JSON").click()
                    import json
                    payload=json.loads(handoff.value.path().read_text())
                    assert payload["metrics"]["total"] == 1 and "evidence" not in payload["items"][0]
                    page.locator("#meeting-filter").select_option("")
                    page.locator("#kind-filter").select_option("")
                    page.get_by_role("button", name="Review queue").click()
                    expect(page.locator("#queue-title")).to_have_text("Review queue")
                    page.get_by_role("button", name="Inspect Schedule supplier follow-up").click()
                    dialog = page.locator("#detail-dialog")
                    assert dialog.get_by_role("button", name="Approve for tracking").is_disabled()
                    dialog.get_by_label("Owner", exact=True).fill("Alex")
                    dialog.get_by_label("Deadline", exact=True).fill("2027-01-25")
                    dialog.get_by_role("button", name="Save metadata").click()
                    expect(dialog.get_by_role("button", name="Approve for tracking")).to_be_enabled()
                    expect(dialog).to_contain_text("Metadata amended")
                    expect(dialog).to_contain_text("owner: Unassigned → Alex")
                    with page.expect_download() as audit_download:
                        dialog.get_by_role("link",name="Download audit CSV").click()
                    assert "amend:" in audit_download.value.path().read_text()
                    dialog.get_by_role("button", name="Approve for tracking").click()
                    dialog.get_by_role("button", name="Mark completed").wait_for()
                    dialog.get_by_role("button", name="Mark completed").click()
                    expect(page.locator("#metric-completed")).to_have_text("1")
                    expect(page.locator("#detail-kind")).to_contain_text("completed")
                    page.get_by_role("button", name="Close detail").click()
                    page.get_by_role("button", name="Workspace").click()
                    page.get_by_role("button", name="Reminder preview").click()
                    assert page.locator("#digest-dialog").is_visible()
                    page.get_by_role("button", name="Close reminders").click()
                    page.screenshot(path=str(artifacts / "workflow.png"), full_page=True)
                    page.set_viewport_size({"width": 390, "height": 844})
                    page.screenshot(path=str(artifacts / "mobile.png"), full_page=True)
                    assert page.evaluate("() => document.documentElement.scrollWidth") <= 390
                    page.set_viewport_size({"width": 1440, "height": 1000})
                    with page.expect_download() as download:
                        page.get_by_role("link", name="Export CSV").click()
                    assert "Schedule supplier follow-up" in download.value.path().read_text(encoding="utf-8")
                    # Refresh the actual page: records stay intact within this session.
                    page.reload()
                    expect(page.locator("#metric-completed")).to_have_text("1")
                    page.locator("#mode").select_option("proposals")
                    page.get_by_role("button", name="Load sample").click()
                    page.locator("#candidates").fill("not json")
                    page.get_by_role("button", name="Extract preview").click()
                    expect(page.locator("#global-message")).to_contain_text("Candidate JSON must be a valid array")
                    page.get_by_role("button", name="Load sample").click()
                    page.get_by_role("button", name="Extract preview").click()
                    expect(page.locator("#preview-count")).to_contain_text("2 extracted")
                    page.get_by_role("button", name="Import selected").click()
                    expect(page.locator("#global-message")).to_contain_text("2 created")
                    page.once("dialog", lambda popup: popup.dismiss())
                    page.get_by_role("button", name="Reset demo").click()
                    expect(page.locator("#metric-completed")).to_have_text("1")
                    page.once("dialog", lambda popup: popup.accept())
                    page.get_by_role("button", name="Reset demo").click()
                    expect(page.locator("#global-message")).to_contain_text("Demo reset")
                    expect(page.locator("#metric-open")).to_have_text("2")
                    expect(page.locator("#metric-review")).to_have_text("2")
                    expect(page.locator("#metric-completed")).to_have_text("0")
                    expect(page.locator("#preview-region")).to_be_hidden()
                    page.screenshot(path=str(artifacts / "reset.png"), full_page=True)
                    assert not errors, errors
                    # Recover gracefully from a failed initial session request.
                    page.route("**/api/session", lambda route: route.abort())
                    page.reload()
                    expect(page.get_by_role("button", name="Reconnect")).to_be_visible()
                    page.unroute("**/api/session")
                    page.get_by_role("button", name="Reconnect").click()
                    expect(page.locator("#metric-open")).to_have_text("2")
                    expect(page.get_by_role("button", name="Reconnect")).to_be_hidden()
                    browser.close()
                    print("Browser smoke passed: stale preview, partial import, duplicates, filters, amend, approve, complete, reminders, CSV, reload, proposal recovery, reset, mobile.")
            finally:
                server.shutdown()
                thread.join(timeout=2)


if __name__ == "__main__":
    main()
