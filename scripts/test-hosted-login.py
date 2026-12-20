"""Verify actual hosted login, session cookies and recovery without business writes."""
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
    output = Path(os.environ["LOCALAPPDATA"]) / "FarmChain/vercel-link/checks/login-reboot"
    output.mkdir(parents=True, exist_ok=True)
    checks, errors = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        expect.set_options(timeout=60000)
        setup = httpx.Client(base_url=url, timeout=30)
        health = setup.get("/backend/api/health")
        assert health.is_success and health.json()["database"] == "mysql"
        response = setup.get("/backend/api/demo/accounts")
        assert response.is_success
        accounts = response.json()["accounts"]
        assert {a["role"] for a in accounts} == {"FARMER", "PACKER", "QA", "ADMIN", "CUSTOMER"}
        assert setup.get("/backend/api/auth/me").status_code == 401
        setup.close()
        print("Hosted health and demo discovery passed", flush=True)
        for account in accounts:
            role = account["role"]
            context = browser.new_context(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
            context.add_init_script("localStorage.setItem(" + json.dumps(f'farmchain:onboarding:v1:{account["id"]}:{"PACKER" if role == "QA" else role}:skip') + ", '1')")
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.set_default_navigation_timeout(120000)
            page.goto(url + "/dang-nhap", wait_until="domcontentloaded")
            # QA shares the facility workspace and uses the email form.
            if role == "QA":
                page.get_by_role("button", name="Đăng nhập bằng email", exact=True).click()
                page.get_by_role("textbox", name="Email", exact=True).fill(account["email"])
                page.locator("#login-password").fill(account["demoPassword"])
            else:
                page.locator(".auth-roles button").filter(has_text=account["roleLabel"]).click()
                expect(page.get_by_role("textbox", name="Email", exact=True)).to_have_value(account["email"])
            page.locator('button[type="submit"]').click()
            page.wait_for_url("**/trace" if role == "CUSTOMER" else "**/dashboard/**")
            expect(page.locator(".consumer-shell" if role == "CUSTOMER" else ".dashboard-shell")).to_be_visible()
            cookie = next(c for c in context.cookies() if c["name"] == "farmchain_session")
            assert cookie["httpOnly"] and cookie["secure"] and cookie["sameSite"] == "Lax"
            session = httpx.Client(base_url=url, timeout=30, cookies={cookie["name"]: cookie["value"]})
            me = session.get("/backend/api/auth/me")
            assert me.is_success and me.json()["user"]["role"] == role
            page.reload(wait_until="domcontentloaded")
            expect(page.locator(".consumer-shell" if role == "CUSTOMER" else ".dashboard-shell")).to_be_visible()
            assert session.get("/backend/api/auth/me").status_code == 200
            page.screenshot(path=str(output / f"{role.lower()}.png"))
            assert session.post("/backend/api/auth/logout", json={}, headers={"Origin": url}).is_success
            assert session.get("/backend/api/auth/me").status_code == 401
            session.close()
            context.close()
            checks.append(role + ": UI login, secure cookie, reload persists session, logout revokes session")
            print(checks[-1], flush=True)

        context = browser.new_context(reduced_motion="reduce")
        page = context.new_page()
        page.set_default_navigation_timeout(120000)
        mode = {"offline": True}
        def discovery(route):
            if mode["offline"]:
                route.fulfill(status=503, json={"detail": "Test outage"})
            else:
                route.continue_()
        page.route("**/backend/api/demo/accounts", discovery)
        page.goto(url + "/dang-nhap", wait_until="domcontentloaded")
        retry = page.get_by_role("button", name="Thử lại", exact=True)
        expect(retry).to_be_visible()
        mode["offline"] = False
        retry.click()
        expect(page.locator(".auth-roles button").first).to_be_enabled()
        expect(retry).to_have_count(0)
        page.screenshot(path=str(output / "login-recovered.png"))
        checks.append("Demo discovery recovers from HTTP 503 without reloading")
        context.close()
        browser.close()
    assert not errors, errors
    result = {"status": "passed", "url": url, "checks": checks, "browserErrors": errors}
    (output / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"PASS: {len(checks)} checks; evidence: {output}")


if __name__ == "__main__":
    main()
