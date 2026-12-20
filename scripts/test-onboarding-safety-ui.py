"""Drawing interaction and recalled-product spotlight, disposable SQLite only."""
import json
from playwright.sync_api import expect, sync_playwright

url='http://127.0.0.1:3001'
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',headless=True)
    setup=browser.new_context()
    assert setup.request.get(url+'/backend/api/health').json()['database']=='sqlite'
    accounts=setup.request.get(url+'/backend/api/demo/accounts').json()['accounts']
    def login(context,role):
        a=next(a for a in accounts if a['role']==role)
        assert context.request.post(url+'/backend/api/auth/login',data={'email':a['email'],'password':a['demoPassword']}).ok
        return a
    farmer=login(setup,'FARMER')
    key='farmchain:onboarding:v1:'+farmer['id']+':FARMER'
    value={'status':'active','current':1,'pending':[],'focus':{},'queue':[1],'farmerVersion':2}
    setup.add_init_script('if(!sessionStorage.getItem('+json.dumps(key)+'))sessionStorage.setItem('+json.dumps(key)+','+json.dumps(json.dumps(value))+')')
    page=setup.new_page();page.set_default_navigation_timeout(120000)
    expect.set_options(timeout=35000)
    writes=[];errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('request',lambda r:writes.append(r.url) if r.method=='POST' and '/backend/' in r.url else None)
    page.goto(url+'/dashboard/vung-trong',wait_until='domcontentloaded')
    expect(page.locator('.tour-next')).to_be_enabled()
    page.locator('.tour-next').click()
    expect(page.locator('.guided-tour')).to_have_count(0)
    page.locator('[data-tour="province"]').select_option(label='Đồng Tháp')
    page.locator('[data-tour="create-area"]').click()
    expect(page.locator('[data-tour="area-editor"]')).to_be_visible()
    expect(page.locator('.guided-tour')).to_have_count(0)
    assert not writes,writes
    setup.close()

    setup=browser.new_context();login(setup,'PACKER')
    lots=setup.request.get(url+'/backend/api/packer/workspace').json()['lots']
    lot=next(l for l in lots if l['code']=='XOAI-001')
    login(setup,'ADMIN')
    if lot['status']!='RECALLED':
        r=setup.request.post(url+'/backend/api/lots/'+lot['id']+'/recall',data={'expected_version':lot['version'],'action':'RECALLED','reason':'Disposable onboarding recall spotlight test'})
        assert r.ok,r.text()
    setup.close()
    guest=browser.new_context(viewport={'width':390,'height':844})
    page=guest.new_page();page.set_default_navigation_timeout(120000)
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('request',lambda r:writes.append(r.url) if r.method=='POST' else None)
    page.goto(url+'/trace/XOAI-001',wait_until='domcontentloaded')
    expect(page.locator('.guided-tour')).to_have_count(0)
    expect(page.locator('[data-tour="customer-recall"]')).to_be_visible()
    assert not writes,writes
    assert not errors,errors
    browser.close()
print(json.dumps({'status':'passed','checks':['Real create-area click opens drawing UI without saving','Recalled passport warning stays visible without a tour'],'tourBusinessWrites':writes}))
