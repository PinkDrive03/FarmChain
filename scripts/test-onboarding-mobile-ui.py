"""Mobile drawers and the packaging form; no business writes during the tour."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import expect,sync_playwright


def run(output):
    url='http://127.0.0.1:3001'
    output.mkdir(parents=True,exist_ok=True)
    writes,errors=[],[]
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        expect.set_options(timeout=35000)
        bootstrap=browser.new_context()
        assert bootstrap.request.get(url+'/backend/api/health').json()['database']=='sqlite','Use only the disposable SQLite test API'
        accounts=bootstrap.request.get(url+'/backend/api/demo/accounts').json()['accounts']
        for role,queue in [('PACKER',list(range(6))),('QA',list(range(4))),('ADMIN',list(range(6)))]:
            context=browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce')
            account=next(a for a in accounts if a['role']==role)
            assert context.request.post(url+'/backend/api/auth/login',data={'email':account['email'],'password':account['demoPassword']}).ok
            if role=='PACKER':
                data=context.request.get(url+'/backend/api/packer/workspace').json()
                before={l['id']:l['availableKg'] for l in data['lots']}
            elif role=='QA':
                data=context.request.get(url+'/backend/api/qa/workspace').json()
                before={r['id']:(r['version'],r['status']) for r in data['requests']}
            key='farmchain:onboarding:v1:'+account['id']+':'+role
            session={'status':'active','current':queue[0],'pending':[],'focus':{},'queue':queue,**{({'PACKER':'packerVersion','QA':'qaVersion','ADMIN':'adminVersion'}[role]):2}}
            context.add_init_script('if(!sessionStorage.getItem('+json.dumps(key)+'))sessionStorage.setItem('+json.dumps(key)+','+json.dumps(json.dumps(session))+')')
            page=context.new_page();page.set_default_navigation_timeout(120000)
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('request',lambda r:writes.append(r.url) if r.method not in ['GET','HEAD','OPTIONS'] and '/backend/' in r.url else None)
            page.goto(url+'/dashboard/tong-quan',wait_until='domcontentloaded')
            for index in queue:
                expect(page.locator('.guided-tour')).to_have_attribute('data-step-index',str(index))
                expect(page.locator('.tour-next')).to_be_enabled()
                if role=='PACKER' and index==3:
                    expect(page.locator('.guided-tour')).not_to_have_attribute('data-fallback','true')
                page.wait_for_function("""()=>{const p=document.querySelector('.tour-caption')?.getBoundingClientRect(),s=document.querySelector('.tour-spotlight')?.getBoundingClientRect();return p&&s&&p.left>=0&&p.top>=0&&p.right<=innerWidth+1&&p.bottom<=innerHeight+1&&(p.right<=s.left||p.left>=s.right||p.bottom<=s.top||p.top>=s.bottom)}""")
                if index in [0,queue[-2]]:page.screenshot(path=str(output/f'{role.lower()}-{index}.png'))
                page.locator('.tour-next').click()
            expect(page.locator('.guided-tour')).to_have_count(0)
            if role=='PACKER':
                after=context.request.get(url+'/backend/api/packer/workspace').json()
                assert before=={l['id']:l['availableKg'] for l in after['lots']}
            elif role=='QA':
                after=context.request.get(url+'/backend/api/qa/workspace').json()
                assert before=={r['id']:(r['version'],r['status']) for r in after['requests']}
            context.close()
            print(role+': mobile drawer/form/tooltip geometry; no stock or QA decision changes',flush=True)
        assert not errors,errors
        assert not writes,writes
        browser.close()
    print(json.dumps({'status':'passed','browserErrors':errors,'tourBusinessWrites':writes}))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    run(parser.parse_args().output)
