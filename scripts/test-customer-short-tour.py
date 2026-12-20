"""Customer has exactly two steps; old sessions and product links remain usable."""
import argparse,json
from pathlib import Path
from playwright.sync_api import expect,sync_playwright

parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args();url=args.url.rstrip('/');args.output.mkdir(parents=True,exist_ok=True)
key='farmchain:onboarding:v1:guest:CUSTOMER'
errors=[];writes=[]
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',headless=True)
    expect.set_options(timeout=45000)
    def context(width=390,locale='vi',legacy=None,skipped=False):
        c=browser.new_context(viewport={'width':width,'height':900},reduced_motion='reduce')
        c.add_init_script('localStorage.setItem("farmchain-locale",'+json.dumps(locale)+')')
        if legacy is not None:c.add_init_script('if(!sessionStorage.getItem('+json.dumps(key)+'))sessionStorage.setItem('+json.dumps(key)+','+json.dumps(json.dumps(legacy))+')')
        if skipped:c.add_init_script('localStorage.setItem('+json.dumps(key+':skip')+',"1")')
        pg=c.new_page();pg.set_default_navigation_timeout(120000)
        pg.on('pageerror',lambda e:errors.append(str(e)))
        pg.on('request',lambda r:writes.append(r.url) if r.method not in ['GET','HEAD','OPTIONS'] and ('/backend/' in r.url or '/api/consumer/' in r.url) else None)
        return c,pg
    for width,locale in [(390,'vi'),(1440,'en')]:
        c,pg=context(width,locale);pg.goto(url+'/trace',wait_until='domcontentloaded')
        expect(pg.locator('.tour-next')).to_be_enabled()
        expect(pg.locator('.tour-caption small')).to_contain_text('1/2')
        expect(pg.locator('#tour-title')).to_have_text('Quét QR hoặc nhập mã' if locale=='vi' else 'Scan QR or enter a code')
        expect(pg.locator('.tour-mascot img')).to_be_visible()
        pg.wait_for_function("""()=>{const p=document.querySelector('.tour-caption').getBoundingClientRect(),s=document.querySelector('.tour-spotlight').getBoundingClientRect();return p.bottom<=innerHeight+1&&(p.right<=s.left||p.left>=s.right||p.bottom<=s.top||p.top>=s.bottom)}""")
        pg.screenshot(path=str(args.output/f'customer-two-step-{width}.png'))
        if width==390:
            pg.get_by_role('button',name='Quét QR sản phẩm',exact=True).click()
            expect(pg.locator('[data-tour="customer-scan-entry"]')).to_be_visible()
            expect(pg.locator('.tour-next')).to_be_enabled()
        pg.locator('.tour-next').click()
        expect(pg.locator('[data-tour="customer-history"]')).to_be_visible()
        expect(pg.locator('.tour-caption small')).to_contain_text('2/2')
        expect(pg.locator('.tour-next')).to_have_text('Hoàn thành' if locale=='vi' else 'Finish')
        pg.locator('.tour-caption footer button').first.click()
        expect(pg.locator('.tour-caption small')).to_contain_text('1/2')
        expect(pg.locator('.tour-next')).to_be_enabled();pg.locator('.tour-next').click()
        expect(pg.locator('.tour-next')).to_be_enabled();pg.locator('.tour-next').click()
        expect(pg.locator('.guided-tour')).to_have_count(0)
        pg.reload(wait_until='domcontentloaded');expect(pg.locator('[data-tour="customer-history"]')).to_be_visible()
        expect(pg.locator('.guided-tour')).to_have_count(0);c.close()
    for status,old_index in [('active',9),('closed',11)]:
        c,pg=context(legacy={'status':status,'current':old_index,'pending':[8],'focus':{}})
        pg.goto(url+'/trace',wait_until='domcontentloaded')
        if status=='active':
            expect(pg.locator('.tour-caption small')).to_contain_text('1/2')
            expect(pg.locator('.tour-next')).to_be_enabled()
            pg.locator('#consumer-code').fill('INVALID-SHORT-TOUR')
            pg.get_by_role('button',name='Tra cứu',exact=True).click()
            pg.wait_for_url('**/trace/INVALID-SHORT-TOUR')
            expect(pg.locator('.guided-tour')).to_have_count(0)
            assert pg.url.endswith('/trace/INVALID-SHORT-TOUR')
        else:
            expect(pg.locator('#consumer-code')).to_be_enabled();expect(pg.locator('.guided-tour')).to_have_count(0)
        c.close()
    c,pg=context(skipped=True);pg.goto(url+'/trace',wait_until='domcontentloaded')
    expect(pg.locator('#consumer-code')).to_be_enabled();expect(pg.locator('.guided-tour')).to_have_count(0)
    pg.locator('.workspace-settings > summary').click();pg.locator('[data-tour="replay"]').click()
    expect(pg.locator('.tour-caption small')).to_contain_text('1/2');c.close()
    c,pg=context();pg.goto(url+'/trace/INVALID-SHORT-TOUR',wait_until='domcontentloaded')
    expect(pg.locator('.consumer-passport-toolbar')).to_be_visible()
    expect(pg.locator('.guided-tour')).to_have_count(0)
    assert pg.url.endswith('/trace/INVALID-SHORT-TOUR')
    c.close();browser.close()
assert not errors,errors
assert not writes,writes
result={'status':'passed','checks':['Exactly 2 steps, VI/EN, desktop/mobile, mini mascot and Back/Finish','Actual QR navigation stays usable','Old 12-step sessions migrate; closed/skip choices remain honored','Manual code and QR deep links are not redirected into a tour'],'businessWrites':writes,'browserErrors':errors}
(args.output/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
