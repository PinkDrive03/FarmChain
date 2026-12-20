"""Hosted smoke check. Reads existing local demo credentials; creates only login/audit sessions."""
import argparse
import json
import os
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    args = parser.parse_args()
    url = args.url.rstrip("/")
    assert url.startswith("https://")
    output = Path(os.environ["LOCALAPPDATA"]) / "FarmChain/vercel-link/checks"
    output.mkdir(parents=True, exist_ok=True)
    checks = []
    with httpx.Client(base_url=url, timeout=60) as client:
        assert client.get("/").status_code == 200
        health = client.get("/backend/api/health").json()
        assert health["status"] == "ok" and health["database"] == "mysql"
        assert client.get("/backend/api/auth/me").status_code == 401
        demo = client.get("/backend/api/demo/accounts")
        assert demo.status_code == 200
        assert {a["role"] for a in demo.json()["accounts"]} == {"FARMER", "PACKER", "QA", "ADMIN", "CUSTOMER"}
        assert client.get("/api/consumer/public/trace/INVALID-VERCEL-CHECK").status_code == 404
        denied = client.post("/backend/api/auth/login", json={"email": "not-an-account@example.org", "password": "invalid-password"}, headers={"Origin": "https://untrusted.invalid", "Sec-Fetch-Site": "cross-site"})
        assert denied.status_code == 403
        manifest = client.get("/manifest.webmanifest")
        assert manifest.status_code == 200 and manifest.json()["name"]
        worker = client.get("/consumer-sw.js")
        assert worker.status_code == 200 and "no-store" in worker.headers["cache-control"]
        checks.append("HTTPS, real MySQL, protected login, explicit demo presets, invalid QR, CSRF, manifest and service worker")

    # Existing development endpoint stays on loopback; no credentials are printed or uploaded.
    accounts = httpx.get(url+"/backend/api/demo/accounts", timeout=60).json()["accounts"]
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        expect.set_options(timeout=60000)
        for role, nav_count in [("FARMER", 4), ("PACKER", 5), ("QA", 5), ("ADMIN", 5)]:
            account = next(a for a in accounts if a["role"] == role)
            context = browser.new_context(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
            context.add_init_script("localStorage.setItem("+json.dumps("farmchain:onboarding:v1:"+account["id"]+":"+("PACKER" if role=="QA" else role)+":skip")+",'1')")
            page = context.new_page()
            page.set_default_timeout(60000)
            page.set_default_navigation_timeout(120000)
            page.on("pageerror", lambda error: errors.append(str(error)))
            if role == "FARMER":
                page.goto(url + "/dang-nhap", wait_until="domcontentloaded")
                expect(page.locator(".auth-roles button")).to_have_count(4)
                expect(page.locator(".auth-roles button").first).to_be_enabled()
                page.wait_for_function("Array.from(document.querySelectorAll('.auth-roles img')).every(i=>i.complete&&i.naturalWidth>0)")
                page.screenshot(path=str(output / "demo-role-picker.png"))
                for preset in accounts:
                    if preset['role']=='QA':continue # legacy QA account remains available by email
                    page.locator(".auth-roles button").filter(has_text=preset["roleLabel"]).click()
                    expect(page.locator('input[type="email"]')).to_have_value(preset["email"])
                    expect(page.locator('#login-password')).to_have_value(preset["demoPassword"])
                page.locator(".auth-roles button").filter(has_text=account["roleLabel"]).click()
                page.locator('button[type="submit"]').click()
                expect(page.locator(".dashboard-shell")).to_be_visible()
            elif role=='QA':
                result=context.request.post(url+'/backend/api/auth/login',data={'email':account['email'],'password':account['demoPassword']},headers={'Origin':url})
                assert result.status==200
                page.goto(url+'/dashboard/tong-quan',wait_until='domcontentloaded')
                expect(page.locator('.dashboard-shell')).to_be_visible()
            else:
                page.goto(url + "/dang-nhap", wait_until="domcontentloaded")
                page.locator(".auth-roles button").filter(has_text=account["roleLabel"]).click()
                page.locator('button[type="submit"]').click()
                expect(page.locator(".dashboard-shell")).to_be_visible()
            expect(page.locator("#workspace-menu nav a")).to_have_count(nav_count)
            expect(page.locator("main h1")).to_be_visible()
            expect(page.locator(".farm-assistant")).to_have_count(1)
            page.get_by_role("button", name="Mở trợ lý Mầm Mơ", exact=True).click()
            page.get_by_role("tab", name="Hỏi trợ lý").click()
            page.get_by_role("button", name="Hôm nay cần làm gì?", exact=True).click()
            expect(page.locator(".assistant-answer")).to_contain_text("Từ dữ liệu hệ thống")
            page.keyboard.press("Escape")
            expect(page.locator("main")).not_to_contain_text("Đang tải…")
            user=context.request.get(url + "/backend/api/auth/me").json()["user"]
            assert user['role']==role
            if role in {'PACKER','QA'}:
                assert user['workspaceRole']=='PACKER'
                assert set(user['roles'])==({'PACKER','QA'} if role=='PACKER' else {'QA'})
                page.goto(url+'/dashboard/kiem-duyet?stage=input',wait_until='domcontentloaded')
                expect(page.locator('[data-tour="facility-input"]')).to_have_attribute('aria-current','page')
                expect(page.locator('[data-tour^="facility-"]')).to_have_count(3)
                page.goto(url+'/dashboard/dong-goi',wait_until='domcontentloaded')
                expect(page.locator('main')).not_to_contain_text('Đang tải…')
                expect(page.get_by_role('link',name='Tạo mẻ đóng gói',exact=True)).to_have_count(1 if role=='PACKER' else 0)
            cookie = next(c for c in context.cookies() if c["name"] == "farmchain_session")
            assert cookie["httpOnly"] and cookie["secure"] and cookie["sameSite"] == "Lax"
            if role != "ADMIN":
                assert context.request.get(url + "/backend/api/admin/control/workspace").status == 403
            assert not page.locator("main [role=alert]").all_text_contents(), role
            page.screenshot(path=str(output / f"{role.lower()}-desktop.png"))
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), role
            page.screenshot(path=str(output / f"{role.lower()}-mobile.png"))
            context.request.post(url + "/backend/api/auth/logout", data={}, headers={"Origin": url})
            context.close()
            checks.append(role + ": hosted login, secure session, live Mam Mo reminders/chat, sidebar, mobile layout and RBAC")
            print(checks[-1], flush=True)

        context = browser.new_context(viewport={"width":390,"height":844},reduced_motion="reduce")
        account = next(a for a in accounts if a["role"] == "CUSTOMER")
        context.add_init_script("localStorage.setItem("+json.dumps("farmchain:onboarding:v1:"+account["id"]+":CUSTOMER:skip")+",'1')")
        page = context.new_page()
        page.set_default_navigation_timeout(120000)
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.goto(url+"/dang-nhap",wait_until="domcontentloaded")
        page.locator(".auth-roles button").filter(has_text=account["roleLabel"]).click()
        page.locator('button[type="submit"]').click()
        page.wait_for_url("**/trace")
        expect(page.locator(".consumer-shell")).to_have_attribute("data-view","mobile")
        assert context.request.get(url+"/backend/api/auth/me").json()["user"]["role"] == "CUSTOMER"
        context.request.post(url+"/backend/api/auth/logout",data={},headers={"Origin":url})
        context.close()
        checks.append("CUSTOMER: demo preset login opens the mobile app")

        context = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
        context.add_init_script("localStorage.setItem('farmchain:onboarding:v1:guest:CUSTOMER:skip','1')")
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url + "/trace", wait_until="networkidle", timeout=120000)
        expect(page.locator(".consumer-shell")).to_have_attribute("data-view", "mobile")
        expect(page.locator(".consumer-bottom button")).to_have_count(3)
        assert page.evaluate("window.isSecureContext && Boolean(navigator.mediaDevices?.getUserMedia)")
        page.locator(".consumer-bottom button").nth(1).click()
        expect(page.get_by_role("button", name="Mở camera")).to_be_visible()
        page.screenshot(path=str(output / "customer-mobile-scanner.png"))
        page.goto(url + "/trace/INVALID-VERCEL-CHECK", wait_until="networkidle", timeout=120000)
        expect(page.locator("main h1")).to_have_text("Chưa mở được hồ sơ")
        expect(page.locator(".consumer-error")).to_contain_text("không tồn tại")
        context.set_offline(True)
        expect(page.locator(".consumer-status [role=alert]")).to_contain_text("mất mạng")
        context.set_offline(False)
        context.close()
        browser.close()
        assert not errors, errors
        checks.append("Customer public mobile PWA, HTTPS camera API, invalid QR and offline state; no JavaScript errors")
    (output / "result.json").write_text(json.dumps({"url": url, "checks": checks}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"PASS: {len(checks)} groups. Artifacts: {output}")


if __name__ == "__main__":
    main()
