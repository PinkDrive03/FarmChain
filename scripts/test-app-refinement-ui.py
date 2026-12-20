"""Changed mobile interactions against the disposable API/Next on 8001/3001."""
import argparse
import json
from pathlib import Path
import uuid
from playwright.sync_api import expect, sync_playwright


def run(output):
    output.mkdir(parents=True, exist_ok=True)
    url = "http://127.0.0.1:3001"
    errors, checks = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width":390,"height":844}, reduced_motion="reduce")
        assert context.request.post(url+"/backend/api/auth/login",data={"email":"nongho@farmchain.demo","password":"Demo@123"}).ok
        page = context.new_page()
        page.set_default_navigation_timeout(120000)
        expect.set_options(timeout=60000)
        page.on("pageerror",lambda e:errors.append(str(e)))
        data = context.request.get(url+"/backend/api/farmer/workspace").json()
        season = next(s for s in data["seasons"] if s["status"]=="ACTIVE")
        marker = "UX check "+uuid.uuid4().hex[:8]
        page.goto(url+"/dashboard/mua-vu?season="+season["id"]+"&action=log",wait_until="domcontentloaded")
        dialog = page.locator('[role=dialog][aria-labelledby="farmer-form-title"]')
        expect(dialog).to_be_visible()
        expect(dialog.get_by_role("button",name="Đóng",exact=True)).to_be_visible()
        assert not dialog.locator(".app-form-extra").evaluate("e=>e.open")
        expect(dialog.locator('[name="notes"]')).not_to_be_visible()
        dialog.get_by_label("Loại hoạt động *",exact=True).select_option("OTHER")
        expect(dialog.locator('[name="notes"]')).to_be_visible()
        assert not dialog.locator('[name="notes"]').evaluate("e=>e.checkValidity()")
        dialog.get_by_label("Loại hoạt động *",exact=True).select_option("IRRIGATION")
        dialog.locator('[name="amount"]').fill("100")
        dialog.locator('[name="method"]').fill("Tưới nhỏ giọt")
        dialog.locator(".app-form-extra > summary").click()
        dialog.locator('[name="notes"]').fill(marker)
        dialog.get_by_role("button",name="Lưu nhật ký",exact=True).click()
        expect(dialog).not_to_be_visible()
        entry = page.locator(".app-activity-entry").filter(has_text=marker)
        expect(entry).to_have_count(1)
        assert not entry.evaluate("e=>e.open")
        entry.locator("summary").first.click()
        expect(entry).to_contain_text(marker)
        expect(entry).to_contain_text("100")
        page.screenshot(path=str(output/"farmer-activity.png"))
        page.goto(url+"/dashboard/vung-trong",wait_until="domcontentloaded")
        expect(page.locator(".growing-area-canvas canvas")).to_be_visible()
        box = page.locator(".growing-area-canvas").bounding_box()
        assert box["width"]>280 and 260<=box["height"]<=321,box
        page.screenshot(path=str(output/"farmer-map.png"))
        checks.append("Required OTHER notes stay visible; optional notes persist through API; compact activity expands; GIS remains full-width")

        # Only the reminder presentation is stubbed: business checks above use the real test API.
        alert = {"id":"routine-ui","message":"Nhắc việc thử nghiệm","source":"WORKFLOW","urgent":False}
        def feed(route):
            route.fulfill(json={"items":[alert],"lots":[],"checkedAt":"2026-12-04T00:00:00Z"})
        page.route("**/backend/api/assistant/workspace",feed)
        page.goto(url+"/dashboard/tong-quan",wait_until="domcontentloaded")
        expect(page.locator(".assistant-nudge")).to_be_visible()
        expect(page.locator(".assistant-nudge")).not_to_be_visible(timeout=12000)
        expect(page.locator(".assistant-count")).to_have_text("1")
        page.get_by_role("button",name="Mở trợ lý Mầm Mơ",exact=True).click()
        expect(page.locator(".assistant-alerts")).to_contain_text(alert["message"])
        alert.update(id="urgent-ui",message="Cảnh báo thử nghiệm",urgent=True)
        page.goto(url+"/dashboard/tong-quan",wait_until="domcontentloaded")
        expect(page.locator(".assistant-nudge")).to_be_visible()
        page.clock.install()
        page.clock.fast_forward(9000)
        expect(page.locator(".assistant-nudge")).to_be_visible()
        checks.append("Routine nudge retracts while mascot/count remain; urgent nudge persists and alerts stay accessible")
        context.close()
        browser.close()
    assert not errors,errors
    (output/"result.json").write_text(json.dumps({"checks":checks,"errors":errors},indent=2),encoding="utf-8")
    print(json.dumps({"checks":checks,"errors":errors},ensure_ascii=False))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    run(parser.parse_args().output)
