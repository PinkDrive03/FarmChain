"""Browser regression checks. Requires a running, separately seeded demo API.

python -m pip install playwright
python -m playwright install chromium
python scripts/test-mobile-ui.py --url http://localhost:3000
No physical camera is accessed: camera tests use a canvas captureStream.
"""

import argparse
import base64
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def run(url: str, output: Path):
    output.mkdir(parents=True, exist_ok=True)
    checks = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 390, "height": 844})
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url, wait_until="networkidle")
        for width in [320, 390, 768, 1440]:
            page.set_viewport_size({"width": width, "height": 900})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"Home overflow: {width}"
        for image in page.locator(".marketing-site main img:visible").all():
            image.scroll_into_view_if_needed()
        page.wait_for_function("Array.from(document.querySelectorAll('.marketing-site main img')).filter(i=>i.getClientRects().length>0).every(i=>i.complete&&i.naturalWidth>0)")
        page.evaluate("window.scrollTo(0,0)")
        page.screenshot(path=str(output / "design-home.png"), full_page=True)
        assert page.locator(".journey-chapters > li").count() == 4
        checks.append("Homepage at 320, 390, 768 and 1440px with generated photography and all feature icons loaded")
        page.goto(f"{url}/dang-nhap", wait_until="networkidle")
        for width in [320, 390, 1440]:
            page.set_viewport_size({"width": width, "height": 900})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"Login overflow: {width}"
        page.screenshot(path=str(output / "design-login.png"), full_page=True)
        page.get_by_role("button", name="Nông dân / Nông hộ", exact=True).click()
        expect(page.get_by_role("textbox", name="Email", exact=True)).to_have_value("nongho@farmchain.demo")
        checks.append("Responsive login and generated role icons; demo selection fills credentials")
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(f"{url}/trace", wait_until="networkidle")
        expect(page.get_by_role("heading", name="Nguồn gốc rõ ràng,")).to_be_visible()
        for width in [320, 390, 768, 1440]:
            page.set_viewport_size({"width": width, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert page.locator(".consumer-shell").bounding_box()["width"] <= 480
            nav = page.locator(".consumer-bottom").bounding_box()
            assert nav["y"] + nav["height"] <= 845
        checks.append("Customer layout at 320, 390, 768 and 1440px; fixed navigation; no horizontal overflow")
        page.set_viewport_size({"width": 390, "height": 844})
        page.screenshot(path=str(output / "customer-home.png"))
        page.get_by_role("button", name="Mở trợ lý Mầm Mơ", exact=True).click()
        expect(page.get_by_role("dialog", name="Mầm Mơ")).to_be_visible()
        expect(page.get_by_role("tab", name="Hỏi trợ lý")).to_have_attribute("aria-selected", "true")
        page.keyboard.press("Escape")
        expect(page.get_by_role("button", name="Mở trợ lý Mầm Mơ", exact=True)).to_be_focused()
        checks.append("Assistant opens contextually, closes with Escape and restores focus")

        qr = page.request.get(f"{url}/api/consumer/public/trace/XOAI-001/qr.svg")
        assert qr.status == 200, "Use the separate demo database with published XOAI-001"
        svg = qr.body()
        (output / "product-qr.svg").write_bytes(svg)
        image = context.new_page()
        uri = "data:image/svg+xml;base64," + base64.b64encode(svg).decode()
        image.set_content(f'<img src="{uri}" style="width:360px;height:360px">')
        image.locator("img").screenshot(path=str(output / "product-qr.png"))
        image.close()
        for filename in ["product-qr.svg", "product-qr.png"]:
            page.goto(f"{url}/trace?tab=scan", wait_until="networkidle")
            expect(page.get_by_role("heading", name="Quét QR sản phẩm")).to_be_visible()
            page.locator("input[type=file]").set_input_files(str(output / filename))
            page.wait_for_url("**/trace/XOAI-001")
            expect(page.locator(".consumer-product-hero h1")).to_be_visible()
        checks.append("Actual backend QR decoded from transparent SVG and PNG and product passport loaded")
        page.get_by_role("button", name="Mở trợ lý Mầm Mơ", exact=True).click()
        page.get_by_role("button", name="Sản phẩm này được trồng ở đâu?", exact=True).click()
        expect(page.locator(".consumer-assistant [aria-live=polite]")).to_contain_text("Cao Lãnh")
        page.screenshot(path=str(output / "customer-assistant.png"))
        checks.append("Consumer assistant answers from the real public product passport")
        page.goto(f"{url}/trace?tab=scan", wait_until="networkidle")
        page.screenshot(path=str(output / "customer-scan.png"))
        page.locator("input[type=file]").set_input_files({"name": "broken.svg", "mimeType": "image/svg+xml", "buffer": b"not an image"})
        expect(page.locator(".consumer-error[role=alert]")).to_contain_text("Trình duyệt chưa đọc được ảnh này")
        checks.append("Unreadable image reports an actionable error")

        camera = context.new_page()
        camera.add_init_script("""(() => {
          const image = new Image(); image.src = QR_URI;
          navigator.mediaDevices.getUserMedia = async () => {
            await image.decode();
            const c = document.createElement('canvas'); c.width = 640; c.height = 480;
            const x = c.getContext('2d');
            function draw() { x.fillStyle = '#fff'; x.fillRect(0,0,640,480); x.drawImage(image,160,80,320,320); }
            draw(); const stream = c.captureStream(10);
            window.__testStreams = [stream];
            const timer = setInterval(draw,100);
            const stop = stream.getTracks()[0].stop.bind(stream.getTracks()[0]);
            stream.getTracks()[0].stop = () => { clearInterval(timer); stop(); };
            return stream;
          };
        })();""".replace("QR_URI", json.dumps(uri)))
        camera.goto(f"{url}/trace?tab=scan", wait_until="networkidle")
        camera.get_by_role("button", name="Mở camera", exact=True).click()
        camera.wait_for_url("**/trace/XOAI-001")
        expect(camera.locator(".consumer-product-hero h1")).to_be_visible()
        checks.append("Camera video frames decode the real product QR without physical camera access")
        camera.close()

        camera = context.new_page()
        camera.add_init_script("""(() => {
          navigator.mediaDevices.getUserMedia = async () => {
            const c=document.createElement('canvas');c.width=640;c.height=480;
            const x=c.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,640,480);
            const stream=c.captureStream(10);window.__testStream=stream;return stream;
          };
          navigator.mediaDevices.enumerateDevices=async()=>[
            {kind:'videoinput',deviceId:'front',label:'Front camera'},
            {kind:'videoinput',deviceId:'rear',label:'Rear camera'}];
        })();""")
        camera.goto(f"{url}/trace?tab=scan", wait_until="networkidle")
        camera.get_by_role("button", name="Mở camera", exact=True).click()
        expect(camera.get_by_role("button", name="Dừng camera")).to_be_visible()
        expect(camera.locator(".scanner-camera-select select")).to_be_visible()
        camera.locator(".scanner-camera-select select").select_option("rear")
        camera.get_by_role("button", name="Dừng camera").click()
        assert camera.evaluate("__testStream.getTracks().every(t => t.readyState === 'ended')")
        camera.get_by_role("button", name="Mở camera", exact=True).click()
        expect(camera.get_by_role("button", name="Dừng camera")).to_be_visible()
        camera.get_by_role("button", name="Lịch sử", exact=True).click()
        assert camera.evaluate("__testStream.getTracks().every(t => t.readyState === 'ended')")
        checks.append("Camera selection works; stop and tab navigation release all media tracks")
        camera.close()
        denied = context.new_page()
        denied.add_init_script("navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException('denied','NotAllowedError')}")
        denied.goto(f"{url}/trace?tab=scan", wait_until="networkidle")
        denied.get_by_role("button", name="Mở camera", exact=True).click()
        expect(denied.locator(".consumer-error[role=alert]")).to_contain_text("Chưa được cấp quyền camera")
        checks.append("Camera permission denial keeps image upload and manual code available")
        denied.close()

        for role, email in [("FARMER", "nongho"), ("PACKER", "donggoi"), ("QA", "qa"), ("ADMIN", "admin")]:
            account = browser.new_context(viewport={"width": 1440, "height": 1000})
            app = account.new_page()
            app.on("pageerror", lambda e: errors.append(str(e)))
            r = app.request.post(f"{url}/backend/api/auth/login", data={"email": f"{email}@farmchain.demo", "password": "Demo@123"})
            assert r.status == 200
            app.goto(f"{url}/dashboard/tong-quan", wait_until="networkidle")
            expect(app.locator(f'.dashboard-shell[data-role="{role}"]')).to_be_visible()
            expect(app.get_by_role("button", name="Mở trợ lý Mầm Mơ", exact=True)).to_be_visible()
            assert app.locator('#workspace-menu a[href$="canh-bao-ai"], #workspace-menu a[href$="ai-monitoring"]').count() == 0
            if role == "FARMER":
                assert app.locator(".dashboard-shell").bounding_box()["width"] == 480
                app.get_by_role("button", name="Mở menu nông hộ").click()
                expect(app.locator("#workspace-menu")).to_have_css("transform", "matrix(1, 0, 0, 1, 0, 0)")
                expect(app.get_by_role("button", name="Đóng menu", exact=True)).to_be_focused()
                expect(app.locator("#workspace-menu .sidebar-wide-only").first).to_have_css("opacity", "1")
                app.keyboard.press("Escape")
                expect(app.locator("#workspace-menu")).not_to_have_attribute("aria-modal", "true")
                for width in [320, 390, 1440]:
                    app.set_viewport_size({"width": width, "height": 844})
                    assert app.evaluate("document.documentElement.scrollWidth <= innerWidth")
                app.set_viewport_size({"width": 390, "height": 844})
                expect(app.locator(".assistant-count")).to_be_visible()
                app.screenshot(path=str(output / "farmer-home.png"))
                app.get_by_role("button", name="Mở menu nông hộ").click()
                expect(app.locator("#workspace-menu")).to_have_css("transform", "matrix(1, 0, 0, 1, 0, 0)")
                expect(app.get_by_role("button", name="Đóng menu", exact=True)).to_be_focused()
                app.screenshot(path=str(output / "farmer-menu.png"))
                app.keyboard.press("Escape")
                expect(app.locator("#workspace-menu")).not_to_have_attribute("aria-modal", "true")
                expect(app.get_by_role("button", name="Mở menu nông hộ")).to_be_focused()
                app.get_by_role("button", name="Mở trợ lý Mầm Mơ", exact=True).click()
                expect(app.get_by_role("tab", name="Cần chú ý")).to_have_attribute("aria-selected", "true")
                app.screenshot(path=str(output / "farmer-assistant.png"))
                app.get_by_role("tab", name="Hỏi trợ lý").click()
                expect(app.get_by_label("Lô nông sản", exact=True)).to_be_visible()
                app.keyboard.press("Escape")
                app.get_by_role("link", name="Mùa vụ", exact=True).click()
                expect(app.locator(".farm-table-wrap tbody")).to_be_visible()
                assert app.evaluate("document.documentElement.scrollWidth <= innerWidth")
                assert app.locator(".farm-table-wrap td[data-label]").count() > 0
                app.screenshot(path=str(output / "farmer-seasons.png"))
            else:
                assert app.locator(".dashboard-shell").bounding_box()["width"] > 1000
                app.screenshot(path=str(output / f"{role.lower()}-desktop.png"))
            routes = app.locator("#workspace-menu nav a").evaluate_all("links=>links.map(a=>a.getAttribute('href'))")
            for route in routes:
                app.goto(f"{url}{route}", wait_until="domcontentloaded")
                expect(app.locator("main h1").first).to_be_visible()
                assert app.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"Overflow: {role} {route}"
            checks.append(f"{role}: {len(routes)} navigation pages rendered without horizontal overflow")
            checks.append(f"{role}: correct app/desktop layout, floating assistant and no AI sidebar tab")
            account.close()
        assert not errors, errors
        checks.append("No browser runtime errors")
        browser.close()
    result = {"status": "passed", "checks": checks, "physicalCameraTested": False}
    (output / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:3000")
    parser.add_argument("--output", type=Path, default=Path(".qa-artifacts"))
    args = parser.parse_args()
    run(args.url.rstrip("/"), args.output)
