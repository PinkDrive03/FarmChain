"""Exercise reduced mobile workflows with the disposable API on :8001, Next on :3001."""
import argparse
import json
from pathlib import Path
import uuid
from playwright.sync_api import expect, sync_playwright


def run(output):
    url="http://127.0.0.1:3001"
    output.mkdir(parents=True,exist_ok=True)
    checks,errors=[],[]
    with sync_playwright() as p:
        browser=p.chromium.launch(channel="chrome",headless=True)
        context=browser.new_context(viewport={"width":390,"height":844},reduced_motion="reduce")
        assert context.request.post(url+"/backend/api/auth/login",data={"email":"nongho@farmchain.demo","password":"Demo@123"}).ok
        page=context.new_page();page.set_default_navigation_timeout(120000);expect.set_options(timeout=60000)
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(url+"/dashboard/tong-quan",wait_until="domcontentloaded")
        expect(page.locator(".app-season-focus")).to_be_visible()
        page.screenshot(path=str(output/"farmer-home.png"))
        page.get_by_role("link",name="Ghi nhật ký",exact=True).click()
        dialog=page.locator('[role=dialog][aria-labelledby="farmer-form-title"]')
        expect(dialog).to_be_visible()
        page.screenshot(path=str(output/"farmer-log.png"))
        page.keyboard.press("Escape");expect(dialog).not_to_be_visible()
        page.goto(url+"/dashboard/mua-vu",wait_until="domcontentloaded")
        expect(page.locator(".app-object-list")).to_be_visible()
        assert not page.locator(".app-filters").evaluate("e=>e.open")
        page.locator(".app-filters > summary").click()
        page.get_by_label("Trạng thái",exact=True).select_option("CANCELLED")
        expect(page.locator(".app-empty")).to_be_visible()
        page.get_by_role("button",name="Xóa bộ lọc",exact=True).click()
        expect(page.locator(".app-object-list")).to_be_visible()
        assert not page.locator(".app-filters").evaluate("e=>e.open")
        page.screenshot(path=str(output/"farmer-seasons.png"))
        page.get_by_role("link",name="Tạo mùa vụ",exact=True).click()
        expect(dialog).to_be_visible()
        expect(dialog.locator('[name="name"]')).to_be_visible()
        assert not dialog.locator(".app-form-extra").evaluate("e=>e.open")
        title="UX season "+uuid.uuid4().hex[:8]
        dialog.locator('[name="name"]').fill(title)
        dialog.locator('[name="actual_area_ha"]').fill("1")
        dialog.locator('button[type="submit"]').click()
        expect(dialog).not_to_be_visible()
        expect(page.locator(".app-object-list")).to_contain_text(title)
        checks.append("Farmer: one primary log action, collapsible filters with reset, season creation with optional fields folded")
        page.goto(url+"/dashboard/vung-trong",wait_until="domcontentloaded")
        expect(page.locator(".growing-area-details h3")).to_be_visible()
        page.screenshot(path=str(output/"farmer-map.png"))
        page.goto(url+"/dashboard/lo-nong-san",wait_until="domcontentloaded")
        expect(page.locator(".app-harvest-list")).to_be_visible()
        page.screenshot(path=str(output/"farmer-harvest.png"))
        context.close()
        context=browser.new_context(viewport={"width":390,"height":844},reduced_motion="reduce")
        page=context.new_page();page.set_default_navigation_timeout(120000)
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(url+"/trace",wait_until="domcontentloaded")
        page.locator("#consumer-code").fill("XOAI-001")
        page.locator("#consumer-code").press("Enter")
        expect(page.locator(".consumer-product-hero h1")).to_be_visible()
        expect(page.locator(".consumer-bottom [aria-current=page]")).to_contain_text("Quét QR")
        assert page.locator(".passport-section[open]").count()==0
        page.screenshot(path=str(output/"customer-passport.png"))
        page.locator(".passport-section > summary").first.click()
        expect(page.locator(".consumer-origin-list")).to_be_visible()
        data=context.request.get(url+"/api/consumer/public/trace/XOAI-001").json()
        assert page.locator(".consumer-origin-list > section").count()==len(data["growingAreas"])
        for width in [320,390,480,1440]:
            page.set_viewport_size({"width":width,"height":844})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.set_viewport_size({"width":390,"height":844})
        page.locator(".passport-section > summary").first.click()
        page.locator(".consumer-bottom button").last.click()
        expect(page.locator(".consumer-history")).to_contain_text("XOAI-001")
        checks.append("Customer: manual lookup, compact passport with all origins available, fixed tabs and saved history")
        assert not errors,errors
        browser.close()
    (output/"results.json").write_text(json.dumps({"checks":checks,"errors":errors},indent=2),encoding="utf-8")
    print(json.dumps({"checks":checks,"errors":errors},ensure_ascii=False))


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--output",type=Path,required=True)
    run(parser.parse_args().output)
