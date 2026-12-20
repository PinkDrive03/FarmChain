"""Consolidated UI and real cross-role workflow against backend/tests/ui_server.py.

Run the disposable API on :8001 and Next with FARMCHAIN_BACKEND_URL pointing to it
on :3001. Mutations below are restricted to that test origin. Chrome is headless.
"""
import argparse
import json
import uuid
import re
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import expect, sync_playwright


def run(url, output):
    assert urlparse(url).hostname == "127.0.0.1" and urlparse(url).port == 3001
    output.mkdir(parents=True, exist_ok=True)
    checks, errors = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        probe = browser.new_context()
        assert probe.request.get(url + "/backend/api/health").json()["database"] == "sqlite", "Use only the disposable SQLite test API"
        probe.close()
        contexts, pages = {}, {}

        def get(role, path):
            r = contexts[role].request.get(url + "/backend" + path)
            assert r.ok, r.text()
            return r.json()

        def post(role, path, body):
            r = contexts[role].request.post(url + "/backend" + path, data=body, headers={"Idempotency-Key": str(uuid.uuid4())})
            assert r.ok, r.text()
            return r.json()

        def visit(role, path):
            pg = pages[role]
            pg.goto(url + path, wait_until="domcontentloaded")
            expect(pg.locator(".dashboard-shell")).to_be_visible()
            expect(pg.locator("main h1")).to_be_visible()
            expect(pg.locator("main")).not_to_contain_text(re.compile("Đang tải|Đang truy vấn"))
            return pg

        for role, email, count in [("FARMER", "nongho", 4), ("PACKER", "donggoi", 4), ("QA", "qa", 3), ("ADMIN", "admin", 5)]:
            context = browser.new_context(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
            pg = context.new_page()
            pg.set_default_navigation_timeout(120000)
            expect.set_options(timeout=30000)
            pg.on("pageerror", lambda e: errors.append(str(e)))
            contexts[role], pages[role] = context, pg
            r = context.request.post(url + "/backend/api/auth/login", data={"email": email + "@farmchain.demo", "password": "Demo@123"})
            assert r.ok, r.text()
            account_id=r.json()["user"]["id"]
            context.add_init_script("localStorage.setItem("+json.dumps("farmchain:onboarding:v1:"+account_id+":"+role+":skip")+",'1')")
            visit(role, "/dashboard/tong-quan")
            links = pg.locator("#workspace-menu nav a")
            assert links.count() == count
            assert pg.locator("#workspace-menu select").count() == 0
            expect(pg.locator(".farm-assistant")).to_have_count(1)
            hrefs = links.evaluate_all("els => els.map(e => e.getAttribute('href'))")
            for href in hrefs:
                visit(role, href)
                # Wait for each workspace's asynchronous database projection.
                expect(pg.locator("main")).not_to_contain_text("Đang tải…")
                assert not pg.locator("main [role=alert]").all_text_contents(), (role, href)
                for width in [390, 1440]:
                    pg.set_viewport_size({"width": width, "height": 1000})
                    assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), (role, href, width)
            visit(role, "/dashboard/tong-quan")
            pg.locator(".workspace-settings > summary").click()
            pg.locator(".workspace-settings-menu select").nth(0).select_option("en")
            expect(pg.locator("#workspace-menu nav a").first).to_have_attribute("aria-label", "Overview")
            pg.locator(".workspace-settings-menu select").nth(1).select_option("dark")
            expect(pg.locator("html")).to_have_attribute("data-mode", "dark")
            if role in {"PACKER", "QA"}:
                expect(pg.locator(".farm-metrics > div").first).not_to_have_css("background-color", "rgb(255, 255, 255)")
            pg.screenshot(path=str(output / f"{role.lower()}-dark-en.png"))
            pg.locator(".workspace-settings-menu select").nth(0).select_option("vi")
            pg.locator(".workspace-settings-menu select").nth(1).select_option("light")
            pg.locator(".workspace-settings > summary").click()
            pg.screenshot(path=str(output / f"{role.lower()}-workspace.png"))
            checks.append(f"{role}: {count} destinations, responsive pages, no duplicate chat/preferences")
            print(checks[-1], flush=True)

        # Old URLs retain contextual modal actions and may not grant another role access.
        pg = visit("FARMER", "/dashboard/ban-giao?lot=missing-test-lot")
        pg.wait_for_url("**/dashboard/lo-nong-san?lot=missing-test-lot")
        pg = visit("PACKER", "/dashboard/qr-xuat-kho")
        pg.wait_for_url("**/dashboard/kho-thanh-pham")
        pg = visit("QA", "/dashboard/cach-ly-thu-hoi")
        pg.wait_for_url("**/dashboard/ho-so-qa?view=issues")
        pg = visit("ADMIN", "/dashboard/blockchain-explorer?metric=chain")
        pg.wait_for_url("**/dashboard/cai-dat?metric=chain&view=blockchain")
        for path in ["/dashboard/cai-dat?view=" + v for v in ["catalog", "audit", "blockchain", "ai", "health"]] + ["/dashboard/tai-khoan?view=organizations", "/dashboard/giam-sat-chuoi?view=quality"]:
            visit("ADMIN", path)
            expect(pages["ADMIN"].locator(".workflow-tabs [aria-current=page]")).to_be_visible()
            assert not pages["ADMIN"].locator("main [role=alert]").all_text_contents(), path
        visit("PACKER", "/dashboard/tai-khoan")
        expect(pages["PACKER"].locator("main h1")).to_contain_text("không dành")
        checks.append("Legacy links, all Admin subviews and role denial")

        # One log modal switches to a real harvest record (no legacy lot-creation form).
        data = get("FARMER", "/api/farmer/workspace")
        season = next(s for s in data["seasons"] if s["status"] == "ACTIVE")
        previous = {l["id"] for l in data["lots"]}
        pg = visit("FARMER", "/dashboard/mua-vu?season=" + season["id"])
        pg.locator("main").get_by_role("link", name="Ghi nhật ký", exact=True).click()
        dialog = pg.locator('[role=dialog][aria-labelledby="farmer-form-title"]')
        expect(dialog).to_be_visible()
        dialog.get_by_label("Loại hoạt động *", exact=True).select_option("HARVEST")
        dialog.locator('[name="quantity"]').fill("10")
        dialog.locator('[name="initial_quality"]').fill("UI TEST — synthetic harvest")
        dialog.locator('button[type="submit"]').click()
        expect(dialog).not_to_be_visible()
        data = get("FARMER", "/api/farmer/workspace")
        root = next(l for l in data["lots"] if l["id"] not in previous)
        pg = visit("FARMER", f'/dashboard/lo-nong-san?lot={root["id"]}')
        pg.locator(f'a[href*="lot={root["id"]}"][href*="action=handover"]').first.click()
        expect(dialog).to_be_visible()
        dialog.locator('[name="target_org_id"]').select_option(data["packers"][0]["id"])
        dialog.locator('[name="quantity_kg"]').fill("10")
        dialog.locator('button[type="submit"]').click()
        expect(dialog).not_to_be_visible()
        data = get("FARMER", "/api/farmer/workspace")
        handover = next(h for h in data["handovers"] if h["sourceLotId"] == root["id"])
        assert next(l for l in data["lots"] if l["id"] == root["id"])["remainingKg"] == 0

        pg = visit("PACKER", f'/dashboard/tiep-nhan-dong-goi?lot={handover["lotId"]}')
        pg.locator("main").get_by_role("link", name="Tiếp nhận", exact=True).click()
        modal = pg.locator('[role=dialog][aria-labelledby="packer-form-title"]')
        expect(modal).to_be_visible()
        modal.locator('[name="location"]').fill("UI TEST")
        modal.locator('[name="reason"]').fill("Synthetic UI workflow: weighed and checked")
        modal.locator('button[type="submit"]').click()
        expect(modal).not_to_be_visible()
        raw = next(l for l in get("PACKER", "/api/packer/workspace")["lots"] if l["id"] == handover["lotId"])
        assert raw["availableKg"] == 10
        assert next(h for h in get("FARMER", "/api/farmer/workspace")["handovers"] if h["id"] == handover["id"])["status"] == "ACCEPTED"

        pg.locator("main").get_by_role("link", name="Đóng gói", exact=True).click()
        expect(modal).to_be_visible()
        modal.get_by_label("Phân hạng nguyên liệu " + raw["code"], exact=True).fill("UI TEST")
        code = "UI-SIMPLE-" + uuid.uuid4().hex[:8].upper()
        for label, value in [("Mã lô *", code), ("Quy cách đóng gói *", "UI TEST box"), ("Khối lượng tịnh mỗi đơn vị (kg) *", "1"), ("Số đơn vị đóng gói *", "10"), ("Phân hạng thành phẩm *", "UI TEST"), ("Vị trí thành phẩm *", "UI TEST")]:
            modal.get_by_label(label, exact=True).fill(value)
        modal.locator('[name="handler"]').fill("UI test operator")
        modal.locator('[name="reason"]').fill("Synthetic UI packing, 10 kg in = 10 kg out")
        modal.locator('button[type="submit"]').click()
        expect(modal).not_to_be_visible()
        pg.wait_for_url("**/dashboard/kho-thanh-pham?lot=**")
        finished = next(l for l in get("PACKER", "/api/packer/workspace")["lots"] if l["code"] == code)
        pg.locator("main").get_by_role("link", name="Gửi QA", exact=True).click()
        expect(modal).to_be_visible()
        modal.locator('[name="reason"]').fill("Synthetic inspection request for UI regression")
        modal.locator('button[type="submit"]').click()
        expect(modal).not_to_be_visible()

        pg = visit("QA", f'/dashboard/kiem-duyet?lot={finished["id"]}')
        pg.locator("main").get_by_role("link", name="Tiếp nhận & phân công", exact=True).click()
        modal = pg.locator('[role=dialog]').filter(has=pg.locator('form select[name="checklist"]'))
        expect(modal).to_be_visible()
        modal.locator('[name="reason"]').fill("Synthetic UI inspection, internal document review only")
        modal.locator('button[type="submit"]').click()
        expect(modal).not_to_be_visible()
        qa = get("QA", "/api/qa/workspace")
        case = next(r for r in qa["requests"] if r["lot"]["id"] == finished["id"])
        checklist = next(c for c in qa["checklists"] if c["id"] == case["checklistId"])
        draft = {"samples": [{"code": "UI-SYNTHETIC", "sampled_on": finished["harvestDate"], "results": [{"item_id": i["id"], "actual_value": "Synthetic document review for automated UI test", "method": "Test fixture review", "threshold": "", "unit": "", "reference": "Synthetic test fixture", "assessment": "PASS", "comment": "Not a real safety assessment", "evidence_ids": []} for i in checklist["items"]]}], "comment": "Synthetic test records", "evidence_ids": []}
        r = contexts["QA"].request.put(url + f'/backend/api/qa/requests/{case["id"]}/draft', data={"expected_version": case["version"], "draft": draft})
        assert r.ok, r.text()
        pg = visit("QA", f'/dashboard/kiem-duyet?lot={finished["id"]}&tab=5')
        pg.get_by_label("Căn cứ ban hành quyết định *", exact=True).fill("Synthetic UI test decision based on the test fixture document review")
        pg.get_by_role("button", name="Ban hành kết quả", exact=True).click()
        expect(pg.locator("main")).to_contain_text("Đã ban hành")
        pg = visit("PACKER", f'/dashboard/kho-thanh-pham?lot={finished["id"]}')
        issue = pg.get_by_role("button", name="Phát hành QR cho lô đã đạt", exact=True)
        if issue.count(): issue.click()
        expect(pg.get_by_role("button", name="Tải QR (SVG)", exact=True)).to_be_visible()
        checks.append("Real temporary DB: Farmer harvest → handover → Packer receipt → packing → QA acceptance/decision → QR")
        print(checks[-1], flush=True)

        public = browser.new_context(viewport={"width": 390, "height": 844})
        public.add_init_script("localStorage.setItem('farmchain:onboarding:v1:guest:CUSTOMER:skip','1')")
        customer = public.new_page()
        customer.on("pageerror", lambda e: errors.append(str(e)))
        customer.goto(url + "/trace/" + code, wait_until="domcontentloaded")
        expect(customer.locator(".consumer-product-hero h1")).to_be_visible()
        assert customer.locator(".consumer-bottom > button").count() == 3
        customer.locator(".passport-section > summary").first.click()
        expect(customer.locator(".consumer-origin-list")).to_contain_text(season["area"])
        customer.get_by_text("Hỏi Mầm Mơ", exact=True).click()
        customer.get_by_role("button", name="Kết quả kiểm định như thế nào?", exact=True).click()
        expect(customer.locator(".consumer-assistant [aria-live=polite] > p")).to_contain_text("Đạt")
        public.set_offline(True)
        expect(customer.locator(".consumer-status")).to_contain_text("mất mạng")
        expect(customer.locator(".consumer-product-hero")).not_to_be_visible()
        public.set_offline(False)
        expect(customer.locator(".consumer-product-hero")).to_be_visible()
        for width, mode in [(320, "mobile"), (390, "mobile"), (1440, "mobile")]:
            customer.set_viewport_size({"width": width, "height": 1000})
            expect(customer.locator(".consumer-shell")).to_have_attribute("data-view", mode)
            assert customer.evaluate("document.documentElement.scrollWidth <= innerWidth")
        customer.screenshot(path=str(output / "customer-passport-web.png"))
        customer.goto(url + "/trace/DOES-NOT-EXIST", wait_until="domcontentloaded")
        expect(customer.locator("main")).to_contain_text("Chưa mở được hồ sơ")
        assert not errors, errors
        checks.append("Public passport, grounded AI answer, three tabs, responsive web/PWA, invalid code and offline freshness")
        print(json.dumps({"checks": checks, "pageErrors": errors}, ensure_ascii=False, indent=2), flush=True)
        (output / "workflow-results.json").write_text(json.dumps({"checks":checks,"pageErrors":errors}, ensure_ascii=False, indent=2), encoding="utf-8")
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:3001")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.url.rstrip("/"), args.output)
