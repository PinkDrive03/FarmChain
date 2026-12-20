"""Read-only hosted onboarding smoke, using existing authorized demo accounts."""
import argparse
import json
import os
from pathlib import Path
import httpx
from playwright.sync_api import expect, sync_playwright

parser=argparse.ArgumentParser();parser.add_argument('--url',required=True)
url=parser.parse_args().url.rstrip('/')
assert url.startswith('https://')
output=Path(os.environ['LOCALAPPDATA'])/'FarmChain/onboarding-checks/hosted'
output.mkdir(parents=True,exist_ok=True)
accounts=httpx.get('http://127.0.0.1:8000/api/demo/accounts',timeout=30).json()['accounts']
checks=[];writes=[];errors=[]
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',headless=True)
    expect.set_options(timeout=60000)
    for role,count in [('FARMER',5),('PACKER',6),('QA',4),('ADMIN',6),('CUSTOMER',2)]:
        context=browser.new_context(viewport={'width':390 if role in ['FARMER','CUSTOMER'] else 1440,'height':900},reduced_motion='reduce')
        account=next(a for a in accounts if a['role']==role)
        r=context.request.post(url+'/backend/api/auth/login',data={'email':account['email'],'password':account['demoPassword']},headers={'Origin':url,'Sec-Fetch-Site':'same-origin'})
        assert r.ok,(role,r.status)
        page=context.new_page();page.set_default_navigation_timeout(120000)
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('request',lambda r:writes.append(r.url) if r.method not in ['GET','HEAD','OPTIONS'] and ('/backend/' in r.url or '/api/consumer/' in r.url) else None)
        page.goto(url+('/trace' if role=='CUSTOMER' else '/dashboard/tong-quan'),wait_until='domcontentloaded')
        for index in range(min(3,count)):
            expect(page.locator('.guided-tour')).to_have_attribute('data-step-index',str(index))
            expect(page.locator('.tour-next')).to_be_enabled()
            expect(page.locator('.tour-mascot img')).to_be_visible()
            if index==1:
                assert ('tab=history' in page.url) if role=='CUSTOMER' else ('/dashboard/tong-quan' not in page.url)
            if index==0:
                page.screenshot(path=str(output/(role.lower()+'.png')))
                assert '/'+str(count) in page.locator('.tour-caption small').inner_text().replace(' ','')
            if index<2:page.locator('.tour-next').click()
        page.get_by_role('button',name='Đóng hướng dẫn',exact=True).click()
        page.reload(wait_until='domcontentloaded')
        expect(page.locator('.farm-assistant')).to_be_visible()
        expect(page.locator('.guided-tour')).to_have_count(0)
        page.locator('.workspace-settings > summary').click()
        page.get_by_role('button',name='Xem lại hướng dẫn',exact=True).click()
        expect(page.locator('.guided-tour')).to_have_attribute('data-step-index','0')
        expect(page.locator('.tour-next')).to_be_enabled()
        page.get_by_role('button',name='Bỏ qua hướng dẫn',exact=True).click()
        assert page.evaluate('(k)=>localStorage.getItem(k+":skip")','farmchain:onboarding:v1:'+account['id']+':'+role)=='1'
        context.close()
        checks.append(role+': auto start, mini mascot, navigation, close, replay and skip')
        print(checks[-1],flush=True)
    guest=browser.new_context(viewport={'width':390,'height':844})
    page=guest.new_page();page.set_default_navigation_timeout(120000)
    page.goto(url+'/trace',wait_until='domcontentloaded')
    expect(page.locator('.guided-tour')).to_have_attribute('data-step-index','0')
    expect(page.locator('.tour-next')).to_be_enabled()
    checks.append('Public Customer guide works without login')
    browser.close()
assert not errors,errors
assert not writes,writes
result={'status':'passed','checks':checks,'businessWrites':writes,'browserErrors':errors}
(output/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
