"""Session, language/theme, keyboard, mobile and anonymous identity checks."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import expect,sync_playwright


def run(output):
    output.mkdir(parents=True,exist_ok=True)
    url='http://127.0.0.1:3001'
    errors=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        context=browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce')
        accounts=context.request.get(url+'/backend/api/demo/accounts').json()['accounts']
        farmer=next(a for a in accounts if a['role']=='FARMER')
        assert context.request.post(url+'/backend/api/auth/login',data={'email':farmer['email'],'password':farmer['demoPassword']}).ok
        page=context.new_page();page.set_default_navigation_timeout(120000);expect.set_options(timeout=35000)
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(url+'/dashboard/tong-quan',wait_until='domcontentloaded')
        expect(page.locator('.tour-next')).to_be_enabled()
        page.get_by_role('button',name='Đóng hướng dẫn',exact=True).click()
        page.reload(wait_until='domcontentloaded')
        expect(page.locator('.app-season-focus')).to_be_visible()
        expect(page.locator('.guided-tour')).to_have_count(0)
        # Closing does not disable a new session.
        fresh=browser.new_context(storage_state=context.storage_state(),reduced_motion='reduce')
        other=fresh.new_page();other.set_default_navigation_timeout(120000)
        other.goto(url+'/dashboard/tong-quan',wait_until='domcontentloaded')
        expect(other.locator('.guided-tour')).to_be_visible();fresh.close()
        page.locator('.workspace-settings > summary').click()
        page.locator('.workspace-settings-menu select').nth(0).select_option('en')
        page.locator('.workspace-settings-menu select').nth(1).select_option('dark')
        page.get_by_role('button',name='Replay guide',exact=True).click()
        expect(page.locator('#tour-title')).to_have_text('Home')
        expect(page.locator('.tour-caption')).to_have_css('background-color','rgb(25, 61, 44)')
        for width,height in [(320,568),(390,844),(740,390)]:
            page.set_viewport_size({'width':width,'height':height})
            page.wait_for_function("""()=>{const p=document.querySelector('.tour-caption')?.getBoundingClientRect(),s=document.querySelector('.tour-spotlight')?.getBoundingClientRect();return p&&s&&p.left>=0&&p.top>=0&&p.right<=innerWidth+1&&p.bottom<=innerHeight+1&&(p.right<=s.left||p.left>=s.right||p.bottom<=s.top||p.top>=s.bottom)}""")
        page.set_viewport_size({'width':390,'height':844})
        page.screenshot(path=str(output/'farmer-dark-en.png'))
        for _ in range(12):
            page.keyboard.press('Tab')
            assert page.evaluate("()=>{const targets=document.querySelectorAll(document.querySelector('.guided-tour').dataset.target);return Boolean(document.activeElement.closest('.tour-caption')||[...targets].some(t=>t.contains(document.activeElement)&&getComputedStyle(t).visibility!=='hidden'))}")
        page.locator('.tour-next').click();expect(page.locator('.guided-tour')).to_have_attribute('data-step-index','1')
        expect(page.locator('.tour-next')).to_be_enabled();page.locator('.tour-next').click()
        expect(page.locator('.guided-tour')).to_have_attribute('data-step-index','2')
        expect(page.locator('.tour-next')).to_be_enabled()
        page.set_viewport_size({'width':740,'height':390})
        page.wait_for_function("""()=>{const p=document.querySelector('.tour-caption').getBoundingClientRect(),s=document.querySelector('.tour-spotlight').getBoundingClientRect();return p.bottom<=innerHeight+1&&(p.right<=s.left||p.left>=s.right||p.bottom<=s.top||p.top>=s.bottom)}""")
        page.set_viewport_size({'width':390,'height':844})
        page.locator('.farmer-bottom-nav [data-tour="nav-mua-vu"]').focus()
        page.keyboard.press('Enter')
        expect(page.locator('.guided-tour')).to_have_attribute('data-step-index','3')
        expect(page.locator('.tour-next')).to_be_enabled()
        page.keyboard.press('Escape')
        expect(page.locator('.guided-tour')).to_have_count(0)
        page.locator('.workspace-settings > summary').click();page.get_by_role('button',name='Replay guide',exact=True).click()
        page.get_by_role('button',name='Skip guide',exact=True).click()
        key='farmchain:onboarding:v1:'+farmer['id']+':FARMER'
        page.locator('.workspace-settings > summary').click();page.get_by_role('button',name='Replay guide',exact=True).click()
        expect(page.locator('.guided-tour')).to_be_visible()
        page.reload(wait_until='domcontentloaded')
        expect(page.locator('.guided-tour')).to_be_visible()
        assert page.evaluate('(k)=>localStorage.getItem(k+":skip")',key)=='1'
        page.keyboard.press('Escape')
        state=context.storage_state();context.close()

        # A skipped Farmer guide does not disable the public or authenticated Customer guide.
        guest=browser.new_context(storage_state=state,viewport={'width':390,'height':844},reduced_motion='reduce')
        guest.request.post(url+'/backend/api/auth/logout',data={})
        pg=guest.new_page();pg.set_default_navigation_timeout(120000)
        pg.goto(url+'/trace',wait_until='domcontentloaded')
        expect(pg.locator('.guided-tour')).to_be_visible()
        pg.get_by_role('button',name='Skip guide',exact=True).click()
        customer=next(a for a in accounts if a['role']=='CUSTOMER')
        assert guest.request.post(url+'/backend/api/auth/login',data={'email':customer['email'],'password':customer['demoPassword']}).ok
        pg.reload(wait_until='domcontentloaded')
        expect(pg.locator('.guided-tour')).to_be_visible()
        guest.close()
        public=browser.new_context(viewport={'width':320,'height':568},reduced_motion='reduce')
        pg=public.new_page();pg.set_default_navigation_timeout(120000)
        pg.route('**/api/consumer/auth/me',lambda r:r.fulfill(status=503,json={'detail':'Unavailable'}))
        pg.goto(url+'/trace',wait_until='domcontentloaded')
        expect(pg.locator('#consumer-code')).to_be_enabled()
        expect(pg.locator('.guided-tour')).to_have_count(0)
        pg.unroute('**/api/consumer/auth/me')
        pg.evaluate("window.dispatchEvent(new Event('online'))")
        expect(pg.locator('.guided-tour')).to_be_visible()
        public.close()
        qr=browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce')
        pg=qr.new_page();pg.set_default_navigation_timeout(120000)
        pg.goto(url+'/trace/XOAI-001',wait_until='domcontentloaded')
        expect(pg.locator('.guided-tour')).to_have_count(0)
        assert pg.url.endswith('/trace/XOAI-001')
        pg.screenshot(path=str(output/'customer-qr-entry.png'))
        qr.close();browser.close()
    assert not errors,errors
    print(json.dumps({'status':'passed','checks':['Close is session-only; a new session starts again','English/dark and 320px/landscape geometry','Keyboard focus and actual navigation interaction','Manual replay survives reload after permanent skip','Guest/account/role preferences are isolated','Unknown identity does not save guest preferences','QR entry stays on the real product passport'],'errors':errors}))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    run(parser.parse_args().output)
