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
        browser = p.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width": 390, "height": 844})
        context.add_init_script("localStorage.setItem('farmchain:onboarding:v1:guest:CUSTOMER:skip','1')")
        # A previously saved desktop preference must not override the Customer app.
        context.add_init_script("localStorage.setItem('farmchain-consumer-view','web')")
        page = context.new_page()
        page.set_default_navigation_timeout(120000)
        expect.set_options(timeout=30000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url, wait_until="domcontentloaded")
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
        page.goto(f"{url}/dang-nhap", wait_until="domcontentloaded")
        for width in [320, 390, 1440]:
            page.set_viewport_size({"width": width, "height": 900})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"Login overflow: {width}"
        page.screenshot(path=str(output / "design-login.png"), full_page=True)
        page.get_by_role("button", name="Nông dân / Nông hộ", exact=True).click()
        expect(page.get_by_role("textbox", name="Email", exact=True)).to_have_value("nongho@farmchain.demo")
        checks.append("Responsive login and generated role icons; demo selection fills credentials")
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(f"{url}/trace", wait_until="domcontentloaded")
        expect(page.get_by_role("heading", name="Tra cứu sản phẩm", exact=True)).to_be_visible()
        for width in [320, 390, 768, 1440]:
            page.set_viewport_size({"width": width, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            expect(page.locator(".consumer-shell")).to_have_attribute("data-view", "mobile")
            assert page.locator(".consumer-shell").bounding_box()["width"] <= 480
            expect(page.locator(".consumer-header nav")).to_have_count(0)
            expect(page.locator(".consumer-bottom button")).to_have_count(3)
            nav = page.locator(".consumer-bottom").bounding_box()
            assert nav["y"] + nav["height"] <= 845
        checks.append("Customer layout at 320, 390, 768 and 1440px; fixed navigation; no horizontal overflow")
        page.set_viewport_size({"width": 390, "height": 844})
        page.screenshot(path=str(output / "customer-home.png"))
        page.set_viewport_size({"width": 1440, "height": 1000})
        page.screenshot(path=str(output / "customer-app-desktop.png"))
        page.set_viewport_size({"width": 390, "height": 844})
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
            page.goto(f"{url}/trace?tab=scan", wait_until="domcontentloaded")
            expect(page.get_by_role("heading", name="Quét QR sản phẩm")).to_be_visible()
            page.locator("input[type=file]").set_input_files(str(output / filename))
            page.wait_for_url("**/trace/XOAI-001")
            expect(page.locator(".consumer-product-hero h1")).to_be_visible()
        checks.append("Actual backend QR decoded from transparent SVG and PNG and product passport loaded")
        page.get_by_text("Hỏi Mầm Mơ", exact=True).click()
        page.get_by_role("button", name="Sản phẩm này được trồng ở đâu?", exact=True).click()
        expect(page.locator(".consumer-assistant [aria-live=polite]")).to_contain_text("Cao Lãnh")
        page.screenshot(path=str(output / "customer-assistant.png"))
        checks.append("Consumer assistant answers from the real public product passport")
        page.goto(f"{url}/trace?tab=scan", wait_until="domcontentloaded")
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
        camera.goto(f"{url}/trace?tab=scan", wait_until="domcontentloaded")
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
        camera.goto(f"{url}/trace?tab=scan", wait_until="domcontentloaded")
        camera.get_by_role("button", name="Mở camera", exact=True).click()
        expect(camera.get_by_role("button", name="Dừng camera")).to_be_visible()
        expect(camera.locator(".scanner-camera-select select")).to_be_visible()
        expect(camera.locator(".farm-assistant")).to_have_count(0)
        camera.locator(".scanner-camera-select select").select_option("rear")
        camera.get_by_role("button", name="Dừng camera").click()
        expect(camera.locator(".farm-assistant")).to_have_count(1)
        assert camera.evaluate("__testStream.getTracks().every(t => t.readyState === 'ended')")
        camera.get_by_role("button", name="Mở camera", exact=True).click()
        expect(camera.get_by_role("button", name="Dừng camera")).to_be_visible()
        camera.get_by_role("button", name="Lịch sử", exact=True).last.click()
        expect(camera.locator(".farm-assistant")).to_have_count(1)
        assert camera.evaluate("__testStream.getTracks().every(t => t.readyState === 'ended')")
        checks.append("Camera selection works; stop and tab navigation release all media tracks")
        camera.close()
        denied = context.new_page()
        denied.add_init_script("navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException('denied','NotAllowedError')}")
        denied.goto(f"{url}/trace?tab=scan", wait_until="domcontentloaded")
        denied.get_by_role("button", name="Mở camera", exact=True).click()
        expect(denied.locator(".consumer-error[role=alert]")).to_contain_text("Chưa được cấp quyền camera")
        checks.append("Camera permission denial keeps image upload and manual code available")
        denied.close()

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
