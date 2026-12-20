"""Customer logout returns to the role picker and invalidates the real session."""
import argparse
import json
from pathlib import Path
from urllib.parse import quote
from playwright.sync_api import expect, sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument('--url', required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
base = args.url.rstrip('/')
args.output.mkdir(parents=True, exist_ok=True)
errors = []
checks = []
with sync_playwright() as p:
    browser = p.chromium.launch(channel='chrome', headless=True)
    context = browser.new_context(viewport={'width': 390, 'height': 844}, reduced_motion='reduce')
    accounts = context.request.get(base + '/backend/api/demo/accounts').json()['accounts']
    customer = next(a for a in accounts if a['role'] == 'CUSTOMER')
    skips = ['farmchain:onboarding:v1:guest:CUSTOMER:skip',
             'farmchain:onboarding:v1:' + quote(customer['id'], safe='') + ':CUSTOMER:skip']
    context.add_init_script('''
        for (const key of %s) localStorage.setItem(key, '1');
        if (!localStorage.getItem('farmchain-dashboard-preferences'))
          localStorage.setItem('farmchain-dashboard-preferences', JSON.stringify({appearance:'dark',locale:'vi'}));
    ''' % json.dumps(skips))
    page = context.new_page()
    page.set_default_timeout(60000)
    page.set_default_navigation_timeout(120000)
    expect.set_options(timeout=60000)
    page.on('pageerror', lambda e: errors.append(str(e)))
    def network_event(event):
        with (args.output / 'auth-network.jsonl').open('a', encoding='utf-8') as log:
            log.write(json.dumps(event, ensure_ascii=False) + '\n')
    page.on('response', lambda r: network_event({'url':r.url, 'status':r.status}) if '/auth/' in r.url else None)
    page.on('requestfailed', lambda r: network_event({'url':r.url, 'failure':r.failure}) if '/auth/' in r.url else None)
    page.goto(base + '/dang-nhap', wait_until='domcontentloaded')
    choices = page.locator('.auth-roles button')
    expect(choices).to_have_count(5)
    expect(choices.last).to_be_enabled()
    choices.filter(has_text=customer['roleLabel']).click()
    page.locator('#credentials button[type=submit]').click()
    page.wait_for_url('**/trace')
    menu = page.locator('.consumer-settings')
    menu.locator('summary').click()
    logout = menu.get_by_role('button', name='Đăng xuất', exact=True)
    expect(logout).to_be_visible()
    assert context.request.get(base + '/api/consumer/auth/me').status == 200
    checks.append('Customer demo login opens authenticated mobile app')

    # A failed request must not pretend that the server session was cleared.
    page.route('**/api/consumer/auth/logout', lambda route: route.fulfill(status=503, json={'detail':'Temporarily unavailable'}))
    logout.click()
    expect(page.locator('.consumer-error[role=alert]')).to_contain_text('Temporarily unavailable')
    expect(logout).to_be_enabled()
    assert '/trace' in page.url
    assert context.request.get(base + '/api/consumer/auth/me').status == 200
    checks.append('Failed logout keeps the session and allows retry')
    page.unroute('**/api/consumer/auth/logout')

    with page.expect_response(lambda r: '/api/consumer/auth/logout' in r.url and r.request.method == 'POST') as response:
        logout.click()
    assert response.value.status == 200
    page.wait_for_url('**/dang-nhap')
    expect(page.locator('.auth-roles button')).to_have_count(5)
    expect(page.locator('.auth-roles button').last).to_be_enabled()
    expect(page.locator('html')).to_have_attribute('data-mode', 'dark')
    assert context.request.get(base + '/backend/api/auth/me').status == 401
    page.reload(wait_until='domcontentloaded')
    expect(page.locator('.auth-roles button').last).to_be_enabled()
    expect(page.locator('html')).to_have_attribute('data-mode', 'dark')
    assert '/dang-nhap' in page.url
    page.screenshot(path=str(args.output / 'customer-logout-role-picker.png'), full_page=True)
    checks.append('Successful logout clears the server session and returns to all five demo roles, including after reload')
    checks.append('Saved dark mode survives Customer logout and reload')

    page.goto(base + '/trace', wait_until='domcontentloaded')
    expect(page.locator('[data-tour="customer-lookup"]')).to_be_visible()
    page.locator('.consumer-settings summary').click()
    expect(page.locator('.consumer-settings').get_by_role('button', name='Đăng nhập', exact=True)).to_be_visible()
    checks.append('Public Customer lookup remains accessible without signing in')
    assert not errors, errors
    browser.close()
result = {'status':'passed', 'checks': checks, 'browserErrors':errors}
(args.output / 'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(result, ensure_ascii=False))
