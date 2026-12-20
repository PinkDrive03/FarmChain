"""Demo picker survives an API outage, retries and respects backend opt-out."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import expect, sync_playwright


def run(url,output):
    output.mkdir(parents=True,exist_ok=True)
    errors=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(channel="chrome",headless=True)
        context=browser.new_context(viewport={"width":1440,"height":1000},reduced_motion="reduce")
        page=context.new_page()
        page.set_default_navigation_timeout(120000)
        expect.set_options(timeout=60000)
        page.on("pageerror",lambda e:errors.append(str(e)))
        mode={"status":503}
        def accounts(route):
            if mode["status"]==200: route.continue_()
            else: route.fulfill(status=mode["status"],json={"detail":"Backend unavailable"})
        page.route("**/backend/api/demo/accounts",accounts)
        page.route("**/backend/api/dashboard",lambda route:route.fulfill(status=503,json={"detail":"Backend unavailable"}))
        page.goto(url+"/dang-nhap",wait_until="domcontentloaded")
        choices=page.locator(".auth-roles button")
        expect(choices).to_have_count(5)
        expect(page.get_by_role("button",name="Thử lại",exact=True)).to_be_enabled()
        assert all(button.is_disabled() for button in choices.all())
        page.screenshot(path=str(output/"roles-during-outage.png"))
        mode["status"]=200
        page.get_by_role("button",name="Thử lại",exact=True).click()
        expect(choices.first).to_be_enabled()
        expect(page.get_by_role("button",name="Thử lại",exact=True)).to_have_count(0)
        for button in choices.all():
            button.click()
            expect(page.get_by_role("textbox",name="Email",exact=True)).to_have_value(__import__('re').compile(r".+@farmchain\.demo"))
            assert page.locator("#login-password").input_value()
        page.screenshot(path=str(output/"five-roles-restored.png"))
        mode["status"]=503
        page.reload(wait_until="domcontentloaded")
        expect(page.get_by_role("button",name="Thử lại",exact=True)).to_be_enabled()
        mode["status"]=200
        page.evaluate("window.dispatchEvent(new Event('online'))")
        expect(choices.first).to_be_enabled()
        for status in [403,404]:
            mode["status"]=status
            page.reload(wait_until="domcontentloaded")
            expect(choices).to_have_count(0)
            expect(page.get_by_role("textbox",name="Email",exact=True)).to_be_visible()
        assert not errors,errors
        browser.close()
    print(json.dumps({"status":"passed","checks":["five visible disabled choices during outage","manual recovery without reload and all presets filled","online recovery","backend demo opt-out honored"],"errors":errors}))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--url",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    run(args.url.rstrip('/'),args.output)
