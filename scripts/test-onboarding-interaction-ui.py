"""Human submit/cancel remains usable after the short guide has finished."""
import argparse
import json
from pathlib import Path
import uuid
from playwright.sync_api import expect,sync_playwright


def run(output):
    url='http://127.0.0.1:3001';output.mkdir(parents=True,exist_ok=True)
    errors=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        expect.set_options(timeout=35000)
        for operation in ['save','cancel']:
            context=browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce')
            assert context.request.get(url+'/backend/api/health').json()['database']=='sqlite'
            account=next(a for a in context.request.get(url+'/backend/api/demo/accounts').json()['accounts'] if a['role']=='FARMER')
            assert context.request.post(url+'/backend/api/auth/login',data={'email':account['email'],'password':account['demoPassword']}).ok
            before=context.request.get(url+'/backend/api/farmer/workspace').json()
            key='farmchain:onboarding:v1:'+account['id']+':FARMER'
            value={'status':'closed','current':4,'pending':[],'focus':{},'farmerVersion':2}
            context.add_init_script('if(!sessionStorage.getItem('+json.dumps(key)+'))sessionStorage.setItem('+json.dumps(key)+','+json.dumps(json.dumps(value))+')')
            page=context.new_page();page.set_default_navigation_timeout(120000)
            writes=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('request',lambda r:writes.append(r.url) if r.method=='POST' and '/backend/api/' in r.url else None)
            page.goto(url+'/dashboard/mua-vu?action=create',wait_until='domcontentloaded')
            expect(page.locator('.guided-tour')).to_have_count(0)
            dialog=page.locator('[role=dialog][aria-labelledby="farmer-form-title"]')
            if operation=='save':
                name='Manual guide '+uuid.uuid4().hex[:8]
                dialog.locator('[name="actual_area_ha"]').fill('1')
                dialog.locator('[name="name"]').fill(name)
                # Enter is a deliberate user submission, not a tour action.
                dialog.locator('[name="name"]').press('Enter')
            else:
                dialog.get_by_role('button',name='Hủy',exact=True).focus()
                page.keyboard.press('Enter')
            expect(dialog).not_to_be_visible()
            expect(page.locator('.guided-tour')).to_have_count(0)
            assert 'action=' not in page.url
            page.screenshot(path=str(output/f'manual-{operation}.png'))
            after=context.request.get(url+'/backend/api/farmer/workspace').json()
            assert len(after['seasons'])==len(before['seasons'])+(operation=='save')
            assert len(after['activities'])==len(before['activities'])
            assert len(writes)==(1 if operation=='save' else 0),writes
            expect(page.locator('.guided-tour')).to_have_count(0)
            final=context.request.get(url+'/backend/api/farmer/workspace').json()
            assert len(final['seasons'])==len(after['seasons'])
            assert len(final['activities'])==len(after['activities'])
            context.close()
        assert not errors,errors
        browser.close()
    print(json.dumps({'status':'passed','checks':['Explicit Enter submits exactly one season','Cancel is respected and form does not reopen','Closed guide stays closed during manual form interactions'],'errors':errors}))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    run(parser.parse_args().output)
