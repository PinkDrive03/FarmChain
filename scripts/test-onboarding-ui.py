"""Read-only onboarding flows against the disposable API on :8001 and Next on :3001."""
import argparse
import json
from pathlib import Path
from urllib.parse import quote
from playwright.sync_api import expect, sync_playwright


def storage_key(account,role):
    return 'farmchain:onboarding:v1:'+quote(account,safe='')+':'+role


def run(output):
    output.mkdir(parents=True,exist_ok=True)
    url='http://127.0.0.1:3001'
    checks,errors,writes=[],[],[]
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        expect.set_options(timeout=35000)
        accounts=browser.new_context().request.get(url+'/backend/api/demo/accounts').json()['accounts']
        for role,count,width in [('FARMER',5,390),('PACKER',6,1440),('QA',4,1440),('ADMIN',6,1440),('CUSTOMER',2,390)]:
            context=browser.new_context(viewport={'width':width,'height':900},reduced_motion='reduce')
            account=next(a for a in accounts if a['role']==role)
            response=context.request.post(url+'/backend/api/auth/login',data={'email':account['email'],'password':account['demoPassword']})
            assert response.ok,response.text()
            if role=='CUSTOMER':
                context.add_init_script("localStorage.setItem('farmchain-consumer-history',JSON.stringify([{code:'XOAI-001',name:'Product',at:'2026-12-04T00:00:00Z'}]))")
            page=context.new_page();page.set_default_navigation_timeout(120000)
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.on('request',lambda request:writes.append(request.url) if request.method not in ['GET','HEAD','OPTIONS'] and ('/backend/' in request.url or '/api/consumer/' in request.url) else None)
            page.goto(url+('/trace' if role=='CUSTOMER' else '/dashboard/tong-quan'),wait_until='domcontentloaded')
            fallback=[]
            for index in range(count):
                tour=page.locator('.guided-tour')
                expect(tour).to_have_attribute('data-step-index',str(index))
                expect(page.locator('.tour-next')).to_be_enabled()
                print(role,index+1,tour.get_attribute('data-step'),flush=True)
                expect(page.locator('.tour-mascot img')).to_be_visible()
                # Tooltip must fit the viewport and must not cover the highlighted area.
                try:
                    page.wait_for_function("""()=>{const p=document.querySelector('.tour-caption')?.getBoundingClientRect(),s=document.querySelector('.tour-spotlight')?.getBoundingClientRect();return p&&s&&p.left>=0&&p.top>=0&&p.right<=innerWidth+1&&p.bottom<=innerHeight+1&&(p.right<=s.left||p.left>=s.right||p.bottom<=s.top||p.top>=s.bottom)}""")
                except Exception:
                    page.screenshot(path=str(output/'failed-geometry.png'))
                    print(page.locator('.guided-tour').inner_text(),flush=True)
                    raise
                if tour.get_attribute('data-fallback'):fallback.append(tour.get_attribute('data-step'))
                if index in [0,4,count-1]:page.screenshot(path=str(output/f'{role.lower()}-{index+1}.png'))
                if role=='FARMER' and index==0:
                    page.locator('.farmer-bottom-nav [data-tour="nav-tong-quan"]').click()
                else:page.locator('.tour-next').click()
                if index==2:
                    expect(tour).to_have_attribute('data-step-index','3')
                    page.locator('.tour-caption footer button').first.click()
                    expect(tour).to_have_attribute('data-step-index','2')
                    page.locator('.tour-next').click()
            expect(page.locator('.guided-tour')).to_have_count(0)
            page.reload(wait_until='domcontentloaded')
            expect(page.locator('.farm-assistant')).to_be_visible()
            expect(page.locator('.guided-tour')).to_have_count(0)
            key=storage_key(account['id'],role)
            assert page.evaluate('(key)=>localStorage.getItem(key+":skip")',key) is None
            page.locator('.workspace-settings > summary').click()
            page.get_by_role('button',name='Xem lại hướng dẫn',exact=True).click()
            expect(page.locator('.guided-tour')).to_have_attribute('data-step-index','0')
            expect(page.locator('.tour-next')).to_be_enabled()
            page.keyboard.press('Escape')
            expect(page.locator('.guided-tour')).to_have_count(0)
            page.locator('.workspace-settings > summary').click()
            page.get_by_role('button',name='Xem lại hướng dẫn',exact=True).click()
            expect(page.locator('.tour-next')).to_be_enabled()
            page.get_by_role('button',name='Bỏ qua hướng dẫn',exact=True).click()
            assert page.evaluate('(key)=>localStorage.getItem(key+":skip")',key)=='1'
            state=context.storage_state()
            context.close()
            # A new visit/session retains only the explicit per-account/role opt-out.
            again=browser.new_context(storage_state=state,viewport={'width':390,'height':844})
            pg=again.new_page();pg.set_default_navigation_timeout(120000)
            pg.goto(url+('/trace' if role=='CUSTOMER' else '/dashboard/tong-quan'),wait_until='domcontentloaded')
            expect(pg.locator('.farm-assistant')).to_be_visible()
            expect(pg.locator('.guided-tour')).to_have_count(0)
            again.close()
            checks.append({'role':role,'steps':count,'deferred':fallback,'geometry':'passed','session':'passed','optOut':'passed'})
            print(role+': '+str(count)+' steps, Back/Next, mini mascot, geometry, replay, close and per-account skip; deferred='+str(fallback),flush=True)

        # Basic Farmer navigation remains available even when there are no records.
        context=browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce')
        account=next(a for a in accounts if a['role']=='FARMER')
        assert context.request.post(url+'/backend/api/auth/login',data={'email':account['email'],'password':account['demoPassword']}).ok
        real=context.request.get(url+'/backend/api/farmer/workspace').json()
        empty={**real,**{k:[] for k in ['areas','seasons','lots','tasks','activities','handovers']}}
        page=context.new_page();page.set_default_navigation_timeout(120000)
        page.route('**/backend/api/farmer/workspace',lambda route:route.fulfill(json=empty))
        page.goto(url+'/dashboard/tong-quan',wait_until='domcontentloaded')
        for index in range(5):
            expect(page.locator('.guided-tour')).to_have_attribute('data-step-index',str(index))
            expect(page.locator('.tour-next')).to_be_enabled()
            expect(page.locator('.guided-tour')).not_to_have_attribute('data-fallback','true')
            page.locator('.tour-next').click()
        expect(page.locator('.guided-tour')).to_have_count(0)
        context.close()
        checks.append('All five Farmer steps work without records or deferred form steps')
        assert not errors,errors
        assert not writes,writes
        browser.close()
    result={'checks':checks,'pageErrors':errors,'businessWrites':writes}
    (output/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print('PASS: all onboarding flows; no business writes')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    run(parser.parse_args().output)
