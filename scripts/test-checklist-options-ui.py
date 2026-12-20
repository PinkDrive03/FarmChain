"""Read-only UI checks with actual hosted configuration; never accepts an inspection."""
import json,os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

HOSTED='https://farmchain-pi.vercel.app';LOCAL='http://localhost:3000'
OUT=Path(os.environ['LOCALAPPDATA'])/'FarmChain/checklist-config';OUT.mkdir(exist_ok=True)
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        c=browser.new_context(viewport={'width':1440,'height':1000},reduced_motion='reduce');expect.set_options(timeout=60000)
        account=next(a for a in c.request.get(HOSTED+'/backend/api/demo/accounts',max_retries=2).json()['accounts'] if a['role']=='PACKER')
        assert c.request.post(HOSTED+'/backend/api/auth/login',data={'email':account['email'],'password':account['demoPassword']},headers={'Origin':HOSTED}).status==200
        c.add_init_script('localStorage.setItem('+json.dumps('farmchain:onboarding:v1:'+account['id']+':PACKER:skip')+',"1")')
        data=c.request.get(HOSTED+'/backend/api/qa/workspace',max_retries=2).json()
        case=next(r for r in data['requests'] if r['stage']=='INPUT')
        crop=next(crop for crop in data['crops'] if crop['name']==case['lot']['crop'])
        eligible=[s for s in data['checklists'] if s['cropTypeId']==crop['id'] and s['organizationId'] in [None,case['lot']['qaOrgId']] and s['status']=='ACTIVE']
        assert eligible
        empty=[True];writes=[]
        def route_request(route):
            path=route.request.url.split('/backend',1)[1]
            if route.request.method!='GET':writes.append(path);route.abort();return
            response=c.request.get(HOSTED+'/backend'+path,max_retries=2)
            if path=='/api/qa/workspace':
                payload=response.json()
                for lot in payload['lots']:
                    if lot['id']==case['lot']['id']:lot.update(cropTypeId=crop['id'],crop='SYNTHETIC translated display label')
                if empty[0]:
                    payload['checklists']=[s for s in payload['checklists'] if s['cropTypeId']!=crop['id']]
                    for request in payload['requests']:
                        if request['lot']['id']==case['lot']['id']:request['checklistId']=None
                else:
                    valid=eligible[0]
                    payload['checklists'] += [{**valid,'id':'synthetic-other-org','organizationId':'other-org'},{**valid,'id':'synthetic-other-crop','cropTypeId':'other-crop'}]
                route.fulfill(status=200,json=payload)
            else:route.fulfill(response=response)
        c.route('**/backend/api/**',route_request)
        page=c.new_page();page.set_default_navigation_timeout(120000)
        url=LOCAL+'/dashboard/kiem-duyet?stage=input&lot='+case['lot']['id']+'&action=accept'
        page.goto(url,wait_until='domcontentloaded')
        form=page.locator('.qa-form');expect(form.locator('select[name=checklist]')).to_be_disabled();expect(form.locator('button[type=submit]')).to_be_disabled()
        form.get_by_role('link',name='Tạo checklist cho nông sản này').click()
        expect(form.locator('select[name=crop]')).to_have_value(crop['id'])
        assert 'return_action=accept' in page.url
        empty[0]=False
        form.get_by_role('button',name='Hủy',exact=True).click()
        page.evaluate("window.dispatchEvent(new Event('focus'))")
        expect(form.locator('select[name=checklist]')).to_be_enabled()
        expect(form.locator('select[name=checklist]')).to_have_value(eligible[0]['id'])
        values=form.locator('select[name=checklist] option').evaluate_all('(items)=>items.map(i=>i.value).filter(Boolean)')
        assert values and 'synthetic-other-org' not in values and 'synthetic-other-crop' not in values
        assert 'action=accept' in page.url and 'stage=input' in page.url
        page.screenshot(path=str(OUT/'checklist-options-desktop.png'))
        page.set_viewport_size({'width':390,'height':844});expect(form.locator('select[name=checklist]')).to_be_visible();page.screenshot(path=str(OUT/'checklist-options-mobile.png'))
        assert not writes,writes
        c.request.post(HOSTED+'/backend/api/auth/logout',data={},headers={'Origin':HOSTED});browser.close()
    (OUT/'ui-result.json').write_text(json.dumps({'status':'passed','crop':crop['name'],'checklistCount':len(values),'businessWrites':writes,'checks':['Empty state blocks incomplete acceptance','Contextual checklist creation keeps crop/lot/stage','Returning to acceptance updates options','Matches crop ID even when display label changes','Excludes another crop and organization','Desktop and mobile']},indent=2),encoding='utf-8')
    print('PASS: checklist selection, crop/org filtering, empty state and return navigation.')
except Exception as error:
    print('Checklist UI check failed:',type(error).__name__,str(error).splitlines()[0]);raise SystemExit(1)
