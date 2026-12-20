"""Slow demo discovery must not block email login or an authenticated dashboard."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import expect,sync_playwright

parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args();url=args.url.rstrip('/');args.output.mkdir(parents=True,exist_ok=True)
errors=[];checks=[]
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',headless=True)
    setup=browser.new_context()
    accounts=setup.request.get(url+'/backend/api/demo/accounts').json()['accounts']
    expect.set_options(timeout=30000)
    guest=browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce')
    page=guest.new_page();page.set_default_navigation_timeout(120000)
    page.on('pageerror',lambda e:errors.append(str(e)))
    pending=[]
    page.route('**/backend/api/demo/accounts',lambda route:pending.append(route))
    page.goto(url+'/dang-nhap',wait_until='domcontentloaded')
    page.get_by_role('button',name='Đăng nhập bằng email',exact=True).click()
    expect(page.get_by_role('textbox',name='Email',exact=True)).to_be_enabled()
    expect(page.locator('.auth-roles button')).to_have_count(5)
    assert pending
    pending.pop().fulfill(status=200,json={'accounts':accounts})
    expect(page.locator('.auth-roles button').first).to_be_enabled()
    page.locator('.auth-roles button').first.click()
    expect(page.get_by_role('textbox',name='Email',exact=True)).not_to_have_value('')
    page.screenshot(path=str(args.output/'demo-ready.png'))
    checks.append('Email login remains usable while demo request is pending; all five presets recover')
    guest.close()
    farmer=next(a for a in accounts if a['role']=='FARMER')
    authenticated=browser.new_context(reduced_motion='reduce')
    r=authenticated.request.post(url+'/backend/api/auth/login',data={'email':farmer['email'],'password':farmer['demoPassword']},headers={'Origin':url} if url.startswith('https://') else {})
    assert r.ok,r.status
    authenticated.add_init_script('localStorage.setItem('+json.dumps('farmchain:onboarding:v1:'+farmer['id']+':FARMER:skip')+',"1")')
    page=authenticated.new_page();page.set_default_navigation_timeout(120000)
    page.on('pageerror',lambda e:errors.append(str(e)))
    pending=[]
    page.route('**/backend/api/demo/accounts',lambda route:pending.append(route))
    page.goto(url+'/dashboard/tong-quan',wait_until='domcontentloaded')
    expect(page.locator('.dashboard-shell')).to_be_visible()
    assert not pending,'An authenticated dashboard must not fetch demo credentials'
    page.goto(url+'/dang-nhap',wait_until='domcontentloaded')
    expect(page.locator('.dashboard-shell')).to_be_visible()
    page.wait_for_url('**/dashboard/tong-quan')
    checks.append('Authenticated dashboard skips demo discovery; login redirect ignores stalled demo request')
    authenticated.close();setup.close();browser.close()
assert not errors,errors
result={'status':'passed','checks':checks,'browserErrors':errors}
(args.output/'ui-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
