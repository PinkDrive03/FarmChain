"""Local browser checks: intro accessibility, contact footer and responsive layout.

Requires Playwright and installed Google Chrome. Uses existing local demo accounts;
does not seed or modify business records. Clipboard writes are stubbed in the test.
"""
import argparse
import json
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright


def run(url, output):
    assert urlparse(url).hostname in {"localhost", "127.0.0.1"}, "Local demo only"
    output.mkdir(parents=True, exist_ok=True)
    checks, errors = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 1000})
        context.add_init_script("Object.defineProperty(navigator,'clipboard',{value:{writeText:async text=>{window.__copiedEmail=text}}})")
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url, wait_until="domcontentloaded")
        expect(page.locator(".marketing-site")).to_have_attribute("data-intro", "active")
        expect(page.locator(".home-intro button")).to_have_count(0)
        expect(page.locator(".home-intro")).to_be_focused()
        page.keyboard.press("Tab")
        expect(page.locator(".home-intro")).to_be_focused()
        page.screenshot(path=str(output / "intro.png"))
        page.wait_for_function("!document.querySelector('.home-intro')", timeout=7000)
        assert not page.locator(".marketing-site > main").evaluate("e=>e.inert")
        expect(page.locator("[data-farm-brand]")).to_be_focused()
        checks.append("Intro completes, traps focus and restores the usable page")

        page.reload(wait_until="domcontentloaded")
        expect(page.locator(".marketing-site")).to_have_attribute("data-intro", "active")
        page.keyboard.press("Escape")
        expect(page.locator(".home-intro")).to_have_count(0)
        assert not page.locator(".marketing-site > main").evaluate("e=>e.inert")
        checks.append("Intro has no skip button; Escape clears the background inert state")

        footer = page.locator(".contact-footer")
        expect(footer).to_contain_text("UEH")
        expect(footer.locator('a[href="tel:0389580739"]')).to_be_attached()
        expect(footer.locator('a[href="mailto:ngchlee1520@gmail.com"]')).to_be_attached()
        expect(footer.get_by_role("link", name="Xem bản đồ")).to_have_attribute("href", "https://www.google.com/maps/search/?api=1&query=UEH")
        footer.get_by_role("button", name="Sao chép email").click()
        expect(footer.get_by_role("button", name="Đã sao chép")).to_be_visible()
        assert page.evaluate("window.__copiedEmail") == "ngchlee1520@gmail.com"
        page.screenshot(path=str(output / "footer-desktop.png"))
        footer.get_by_role("button", name="Lên đầu trang").click()
        page.wait_for_function("window.scrollY < 2")
        checks.append("Contact details, map, copy action and back-to-top work")

        for width in [320, 390, 768, 1440]:
            page.set_viewport_size({"width": width, "height": 900})
            footer.scroll_into_view_if_needed()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"Overflow: {width}"
        page.set_viewport_size({"width": 390, "height": 844})
        footer.scroll_into_view_if_needed()
        page.screenshot(path=str(output / "footer-mobile.png"))
        checks.append("Homepage and footer fit 320, 390, 768 and 1440px")
        context.close()

        for options, label in [({"reduced_motion": "reduce"}, "reduced motion"), ({"java_script_enabled": False}, "no JavaScript")]:
            safe = browser.new_context(**options)
            safe_page = safe.new_page()
            safe_page.goto(url, wait_until="load")
            expect(safe_page.locator("#home-title")).to_be_visible()
            assert not safe_page.locator(".marketing-site > main").evaluate("e=>e.inert")
            assert safe_page.locator(".home-intro").count() == 0 or not safe_page.locator(".home-intro").is_visible()
            safe.close()
            checks.append(f"Page remains accessible with {label}")

        english = browser.new_context(reduced_motion="reduce")
        english.add_init_script("localStorage.setItem('farmchain-locale','en')")
        en = english.new_page()
        en.goto(url, wait_until="domcontentloaded")
        expect(en.locator(".contact-footer")).to_contain_text("Address:")
        expect(en.get_by_role("button", name="Back to top")).to_be_attached()
        english.close()
        checks.append("English footer uses the shared locale")

        for role, account in [("FARMER", "nongho"), ("PACKER", "donggoi"), ("QA", "qa"), ("ADMIN", "admin")]:
            app = browser.new_context(viewport={"width": 1440, "height": 1000})
            result = app.request.post(url + "/backend/api/auth/login", data={"email": account + "@farmchain.demo", "password": "Demo@123"})
            assert result.status == 200, f"Local demo login failed: {role}"
            screen = app.new_page()
            screen.on("pageerror", lambda error: errors.append(str(error)))
            screen.goto(url + "/dashboard/tong-quan", wait_until="domcontentloaded")
            expect(screen.locator(f'.dashboard-shell[data-role="{role}"]')).to_be_visible()
            expect(screen.locator(".contact-footer--workspace")).to_have_count(1)
            expect(screen.locator(".contact-footer--workspace")).to_contain_text("ngchlee1520@gmail.com")
            screen.locator(".contact-footer").scroll_into_view_if_needed()
            assert screen.evaluate("document.documentElement.scrollWidth <= innerWidth")
            screen.screenshot(path=str(output / f"footer-{role.lower()}.png"))
            if role == "FARMER":
                screen.goto(url + "/dashboard/vung-trong", wait_until="domcontentloaded")
                expect(screen.locator(".growing-area-canvas")).to_be_visible()
                for width in [320, 390, 1440]:
                    screen.set_viewport_size({"width": width, "height": 900})
                    canvas = screen.locator(".growing-area-canvas").bounding_box()
                    pane = screen.locator(".growing-area-map-pane").bounding_box()
                    details = screen.locator(".growing-area-details").bounding_box()
                    assert canvas["width"] > 200 and details["y"] >= pane["y"] + pane["height"] - 1
                    assert screen.evaluate("document.documentElement.scrollWidth <= innerWidth")
            app.request.post(url + "/backend/api/auth/logout")
            app.close()
            checks.append(f"{role}: shared contact footer and responsive layout")
        browser.close()
    assert not errors, errors
    results = {"checks": checks, "passed": len(checks), "pageErrors": errors}
    (output / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:3000")
    parser.add_argument("--output", type=Path, default=Path(".qa-artifacts/presentation"))
    args = parser.parse_args()
    run(args.url.rstrip("/"), args.output)
