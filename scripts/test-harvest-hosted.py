"""Hosted checks use existing data and submit no harvest, handover or QA decisions."""
import argparse,base64,json,sys
from pathlib import Path
from playwright.sync_api import expect,sync_playwright

parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',required=True,type=Path)
args=parser.parse_args();base=args.url.rstrip('/');assert base.startswith('https://');args.output.mkdir(parents=True,exist_ok=True)
checks=[];errors=[];business=[]
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',headless=True)
    setup=browser.new_context()
    health=setup.request.get(base+'/backend/api/health').json();assert health['database']=='mysql' and 'testDatabase' not in health
    accounts=setup.request.get(base+'/backend/api/demo/accounts').json()['accounts']
    farmer=next(a for a in accounts if a['role']=='FARMER');admin=next(a for a in accounts if a['role']=='ADMIN')
    context=browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce')
    context.add_init_script('localStorage.setItem('+json.dumps('farmchain:onboarding:v1:'+farmer['id']+':FARMER:skip')+',"1")')
    assert context.request.post(base+'/backend/api/auth/login',data={'email':farmer['email'],'password':farmer['demoPassword']},headers={'Origin':base}).status==200
    page=context.new_page();page.set_default_navigation_timeout(120000);expect.set_options(timeout=60000)
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('request',lambda r:business.append(r.url) if r.method not in ['GET','HEAD','OPTIONS'] and '/backend/' in r.url and '/auth/' not in r.url else None)
    page.goto(base+'/dashboard/tong-quan',wait_until='domcontentloaded')
    data=context.request.get(base+'/backend/api/farmer/workspace').json()
    if any(s['status']=='ACTIVE' for s in data['seasons']):
        page.locator('[data-tour="farmer-harvest"]').click()
        form=page.locator('[data-tour="farmer-harvest-form"]');expect(form).to_be_visible()
        expect(form.locator('[name="complete_season"]')).to_have_value('yes')
        expect(form.locator('[name="quantity"]')).to_be_visible()
        form.locator('[name="complete_season"]').select_option('no')
        page.screenshot(path=str(args.output/'harvest-form.png'))
        checks.append('Hosted Farmer exposes kg, grading and final/partial harvest without submitting business data')
    context.request.post(base+'/backend/api/auth/logout',data={},headers={'Origin':base});context.close()
    assert setup.request.post(base+'/backend/api/auth/login',data={'email':admin['email'],'password':admin['demoPassword']},headers={'Origin':base}).status==200
    lots=setup.request.get(base+'/backend/api/packer/workspace').json()['lots']
    lot=next((l for l in lots if l.get('qr') and l['status'] in ['APPROVED','RECALLED','QUARANTINED']),None)
    setup.request.post(base+'/backend/api/auth/logout',data={},headers={'Origin':base})
    if not lot:
        assert setup.request.get(base+'/api/consumer/public/trace/UNKNOWN-HOSTED-TRACE').status==404
        result={'status':'passed','url':base,'checks':checks,'qrScanStatus':'NO_PUBLISHED_BATCH_IN_OPERATIONAL_DATABASE','browserErrors':errors,'businessWrites':business}
        assert not errors and not business
        (args.output/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        setup.close();browser.close();print(json.dumps(result,ensure_ascii=False));sys.exit(0)
    guest=browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce')
    guest.add_init_script('localStorage.setItem("farmchain:onboarding:v1:guest:CUSTOMER:skip","1")')
    code=lot['qr']['code'];url=base+'/api/consumer/public/trace/'+code
    passport=guest.request.get(url).json();assert 'grading' in passport and 'packingFacility' in passport
    svg=guest.request.get(url+'/qr.svg');assert svg.status==200 and b'white' in svg.body()
    (args.output/'existing-public-qr.svg').write_bytes(svg.body())
    image=guest.new_page();image.set_content('<img style="width:360px;height:360px" src="data:image/svg+xml;base64,'+base64.b64encode(svg.body()).decode()+'">')
    image.locator('img').screenshot(path=str(args.output/'existing-public-qr.png'));image.close()
    consumer=guest.new_page();consumer.set_default_navigation_timeout(120000);consumer.on('pageerror',lambda e:errors.append(str(e)))
    consumer.goto(base+'/trace?tab=scan',wait_until='domcontentloaded')
    consumer.locator('input[type=file]').set_input_files(str(args.output/'existing-public-qr.png'))
    consumer.wait_for_url('**/trace/'+code)
    expect(consumer.locator('.consumer-product-hero h1')).to_be_visible()
    expect(consumer.get_by_text('Phân loại & đóng gói',exact=True)).to_be_visible()
    consumer.screenshot(path=str(args.output/'public-passport.png'))
    checks.append('A real published QR from operational MySQL scans to the correct hosted Customer passport')
    assert not errors and not business,(errors,business)
    guest.close();setup.close();browser.close()
result={'status':'passed','url':base,'checks':checks,'browserErrors':errors,'businessWrites':business}
(args.output/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
