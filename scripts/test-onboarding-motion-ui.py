"""Exercise real tour navigation and sample the visible motion between steps."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument('--url', required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
base = args.url.rstrip('/')
args.output.mkdir(parents=True, exist_ok=True)
errors, writes, results = [], [], []
counts = {'FARMER':5, 'PACKER':8, 'QA':8, 'ADMIN':6, 'CUSTOMER':2}
with sync_playwright() as p:
    browser = p.chromium.launch(channel='chrome', headless=True)
    setup = browser.new_context()
    accounts = setup.request.get(base + '/backend/api/demo/accounts').json()['accounts']
    expect.set_options(timeout=60000)
    scenarios = [(role, 390 if role in ['FARMER','CUSTOMER'] else 1440, False) for role in counts]
    scenarios += [('PACKER',390,False), ('FARMER',320,True), ('CUSTOMER',390,True)]
    for role, width, reduced in scenarios:
        account = next(a for a in accounts if a['role'] == role)
        context = browser.new_context(viewport={'width':width,'height':900}, reduced_motion='reduce' if reduced else 'no-preference')
        response = context.request.post(base + '/backend/api/auth/login', data={'email':account['email'],'password':account['demoPassword']}, headers={'Origin':base} if base.startswith('https://') else {})
        assert response.ok, (role,response.status)
        if reduced:
            context.add_init_script("localStorage.setItem('farmchain-locale','en');localStorage.setItem('farmchain-dashboard-preferences',JSON.stringify({locale:'en',appearance:'dark'}))")
        page = context.new_page()
        page.set_default_navigation_timeout(120000)
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('request', lambda r: writes.append(r.url) if r.method not in ['GET','HEAD','OPTIONS'] and ('/backend/' in r.url or '/api/consumer/' in r.url) else None)
        page.goto(base + ('/trace' if role == 'CUSTOMER' else '/dashboard/tong-quan'), wait_until='domcontentloaded')
        samples = []
        for index in range(counts[role]):
            expect(page.locator('.tour-next')).to_be_enabled()
            expect(page.locator('.guided-tour')).to_have_attribute('data-step-index',str(index))
            page.wait_for_function('''()=>{
                const p=document.querySelector('.tour-caption').getBoundingClientRect(),s=document.querySelector('.tour-spotlight').getBoundingClientRect();
                return p.left>=0&&p.top>=0&&p.bottom<=innerHeight+1&&p.right<=innerWidth+1&&
                  (p.right<=s.left||p.left>=s.right||p.bottom<=s.top||p.top>=s.bottom);
            }''')
            if reduced:
                properties = page.locator('.tour-caption').evaluate('e=>getComputedStyle(e).transitionProperty').split(', ')
                assert not set(properties) & {'all','transform','translate','left','top'}, properties
            if index == counts[role]-1:
                page.screenshot(path=str(args.output / f'{role.lower()}-{width}-{reduced}.png'))
                page.locator('.tour-next').click()
                break
            # Track actual rendered positions and DOM identity, rather than only CSS declarations.
            page.evaluate('''()=>{
                const spotlight=document.querySelector('.tour-spotlight'),caption=document.querySelector('.tour-caption');
                window.__tourMotion={frames:[],missing:false,replaced:false,stop:false};
                function sample(){
                    const t=window.__tourMotion,s=document.querySelector('.tour-spotlight'),p=document.querySelector('.tour-caption');
                    if(!s||!p)t.missing=true;
                    else {const r=s.getBoundingClientRect(),c=p.getBoundingClientRect();t.frames.push([r.x,r.y,r.width,r.height,c.x,c.y]);if(s!==spotlight||p!==caption)t.replaced=true;}
                    if(!t.stop)requestAnimationFrame(sample);
                }
                requestAnimationFrame(sample);
            }''')
            page.locator('.tour-next').click()
            expect(page.locator('.guided-tour')).to_have_attribute('data-step-index',str(index+1))
            expect(page.locator('.tour-next')).to_be_enabled()
            motion = page.evaluate('()=>{window.__tourMotion.stop=true;return window.__tourMotion}')
            assert not motion['missing'] and not motion['replaced'], (role,index,'Tour flashed or remounted')
            unique = len({tuple(round(v,1) for v in row) for row in motion['frames']})
            if not reduced:
                assert unique >= 3, (role,index,'No intermediate slide positions',unique,motion['frames'][0],motion['frames'][-1],page.locator('.tour-caption').evaluate('e=>[getComputedStyle(e).transition,getComputedStyle(e).transform]'))
            samples.append(unique)
            if index == 0:
                page.locator('.tour-caption footer button').first.click()
                expect(page.locator('.guided-tour')).to_have_attribute('data-step-index','0')
                expect(page.locator('.tour-next')).to_be_enabled()
                page.locator('.tour-next').click()
                expect(page.locator('.guided-tour')).to_have_attribute('data-step-index','1')
                expect(page.locator('.tour-next')).to_be_enabled()
        expect(page.locator('.guided-tour')).to_have_count(0)
        if role == 'FARMER':
            page.locator('.farmer-bottom-nav [data-tour="nav-vung-trong"]').click()
            page.wait_for_url('**/dashboard/vung-trong')
            page.locator('.workspace-settings > summary').click()
            page.locator('[data-tour="replay"]').click()
            page.wait_for_url('**/dashboard/tong-quan')
            expect(page.locator('.tour-next')).to_be_enabled()
            expect(page.locator('.guided-tour')).to_have_attribute('data-step-index','0')
            page.locator('.tour-close').click()
            expect(page.locator('.guided-tour')).to_have_count(0)
        results.append({'role':role,'width':width,'reducedMotion':reduced,'intermediatePositions':samples})
        print(json.dumps(results[-1]), flush=True)
        context.close()
    setup.close()
    browser.close()
assert not errors, errors
assert not writes, writes
result = {'status':'passed','scenarios':results,'browserErrors':errors,'businessWrites':writes}
(args.output/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
