"""Mầm Mơ integration checks against the disposable API/Next on 8001/3001."""
import argparse
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def run(output):
    url = "http://127.0.0.1:3001"
    output.mkdir(parents=True, exist_ok=True)
    checks, errors = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        expect.set_options(timeout=60000)
        for role, email in [("FARMER", "nongho"), ("PACKER", "donggoi"), ("QA", "qa"), ("ADMIN", "admin")]:
            context = browser.new_context(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
            result = context.request.post(url + "/backend/api/auth/login", data={"email": email + "@farmchain.demo", "password": "Demo@123"})
            assert result.ok, result.text()
            page = context.new_page()
            page.set_default_navigation_timeout(120000)
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(url + "/dashboard/tong-quan", wait_until="domcontentloaded")
            launcher = page.get_by_role("button", name="Mở trợ lý Mầm Mơ", exact=True)
            expect(launcher).to_be_visible()
            expect(page.locator(".farm-assistant")).to_have_count(1)
            launcher.click()
            expect(page.locator(".assistant-panel")).to_be_visible()
            page.get_by_role("tab", name="Hỏi trợ lý").click()
            page.get_by_role("button", name="Hôm nay cần làm gì?", exact=True).click()
            expect(page.locator(".assistant-answer")).to_contain_text("Từ dữ liệu hệ thống")
            page.screenshot(path=str(output / f"{role.lower()}-chat.png"))
            page.set_viewport_size({"width": 390, "height": 844})
            panel = page.locator(".assistant-panel").bounding_box()
            assert panel and panel["x"] >= 0 and panel["x"] + panel["width"] <= 391 and panel["y"] >= 0, (role, panel)
            page.screenshot(path=str(output / f"{role.lower()}-mobile.png"))
            page.keyboard.press("Escape")
            expect(page.locator(".assistant-panel")).to_have_count(0)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            # Network loss must clear stale reminders and never show a clean bill of health.
            context.set_offline(True)
            page.get_by_role("button", name="Mở trợ lý Mầm Mơ", exact=True).click()
            page.get_by_role("tab", name="Cần chú ý").click()
            expect(page.locator(".assistant-load-error")).to_contain_text("kết nối mạng")
            expect(page.locator(".assistant-clear")).to_have_count(0)
            context.set_offline(False)
            expect(page.locator(".assistant-load-error")).to_have_count(0)
            context.close()
            checks.append(role + ": live feed, scoped chat, one mascot, mobile bounds, Escape and offline freshness")
            print(checks[-1], flush=True)

        context = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
        page = context.new_page()
        page.set_default_navigation_timeout(120000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url + "/trace/XOAI-001", wait_until="domcontentloaded")
        expect(page.locator(".consumer-product-hero h1")).to_be_visible()
        page.get_by_role("button", name="Hỏi Mầm Mơ", exact=True).click()
        page.get_by_role("button", name="Sản phẩm này được trồng ở đâu?", exact=True).click()
        expect(page.locator(".consumer-assistant [aria-live=polite]")).to_contain_text("Cao Lãnh")
        page.screenshot(path=str(output / "customer-mobile.png"))
        page.keyboard.press("Escape")
        page.locator(".consumer-settings > summary").click()
        page.locator(".consumer-settings select").first.select_option("en")
        expect(page.locator(".consumer-settings select")).to_have_count(1)
        page.locator(".consumer-settings > summary").click()
        page.set_viewport_size({"width": 1440, "height": 1000})
        page.get_by_role("button", name="Ask Mam Mo", exact=True).click()
        expect(page.get_by_role("tab", name="Ask assistant")).to_be_visible()
        expect(page.locator(".consumer-shell")).to_have_attribute("data-view", "mobile")
        page.screenshot(path=str(output / "customer-app-desktop-en.png"))
        context.set_offline(True)
        expect(page.locator(".consumer-assistant")).to_have_count(0)
        context.close()
        checks.append("Customer: product-grounded public answer, web/mobile, English and cleared product chat offline")
        assert not errors, errors
        browser.close()
    (output / "result.json").write_text(json.dumps({"checks": checks, "errors": errors}, indent=2), encoding="utf-8")
    print(f"PASS: {len(checks)} groups")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)
