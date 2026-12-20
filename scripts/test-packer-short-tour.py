"""Packer has six steps, including one real packaging form; no business writes."""
import argparse,json
from pathlib import Path
from playwright.sync_api import expect,sync_playwright

parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args();url=args.url.rstrip('/');args.output.mkdir(parents=True,exist_ok=True)
errors=[];writes=[]
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',headless=True)
    setup=browser.new_context()
    accounts=setup.request.get(url+'/backend/api/demo/accounts').json()['accounts']
    account=next(a for a in accounts if a['role']=='PACKER')
    key='farmchain:onboarding:v1:'+account['id']+':PACKER'
    expect.set_options(timeout=45000)
    def context(width=390,locale='vi',legacy=None,skipped=False):
        c=browser.new_context(viewport={'width':width,'height':900},reduced_motion='reduce')
        r=c.request.post(url+'/backend/api/auth/login',data={'email':account['email'],'password':account['demoPassword']},headers={'Origin':url} if url.startswith('https://') else {})
        assert r.ok,r.status
        c.add_init_script('localStorage.setItem("farmchain-locale",'+json.dumps(locale)+')')
        if legacy is not None:c.add_init_script('if(!sessionStorage.getItem('+json.dumps(key)+'))sessionStorage.setItem('+json.dumps(key)+','+json.dumps(json.dumps(legacy))+')')
        if skipped:c.add_init_script('localStorage.setItem('+json.dumps(key+':skip')+',"1")')
        pg=c.new_page();pg.set_default_navigation_timeout(120000)
        pg.on('pageerror',lambda e:errors.append(str(e)))
        pg.on('request',lambda r:writes.append(r.url) if r.method not in ['GET','HEAD','OPTIONS'] and '/backend/' in r.url else None)
        return c,pg
    for width,locale in [(390,'vi'),(1440,'en')]:
        c,pg=context(width,locale);pg.goto(url+'/dashboard/tong-quan',wait_until='domcontentloaded')
        paths=['tong-quan','tiep-nhan-dong-goi','dong-goi','dong-goi?action=transform','kho-thanh-pham','tong-quan']
        titles=['Tổng quan','Tiếp nhận','Đóng gói','Form đóng gói','Quản lý lô thành phẩm','Mầm Mơ'] if locale=='vi' else ['Overview','Receiving','Packaging','Packaging form','Finished lots','Mam Mo']
        for index in range(6):
            expect(pg.locator('.tour-next')).to_be_enabled()
            expect(pg.locator('.tour-caption small')).to_contain_text(str(index+1)+'/6')
            expect(pg.locator('#tour-title')).to_have_text(titles[index])
            assert pg.url.endswith('/dashboard/'+paths[index])
            if index==3:
                expect(pg.locator('[data-tour="packer-transform-form"]')).to_be_visible()
                expect(pg.locator('.guided-tour')).not_to_have_attribute('data-fallback','true')
                expect(pg.locator('[aria-labelledby="packer-form-title"]')).to_be_visible()
            else:
                assert 'action=' not in pg.url
                expect(pg.locator('[aria-labelledby="packer-form-title"]')).to_have_count(0)
            expect(pg.locator('.tour-mascot img')).to_be_visible()
            pg.wait_for_function("""()=>{const p=document.querySelector('.tour-caption').getBoundingClientRect(),s=document.querySelector('.tour-spotlight').getBoundingClientRect();return p.bottom<=innerHeight+1&&(p.right<=s.left||p.left>=s.right||p.bottom<=s.top||p.top>=s.bottom)}""")
            if index in [0,3,5]:pg.screenshot(path=str(args.output/f'packer-{width}-{index+1}.png'))
            if index==2:
                pg.locator('.tour-caption footer button').first.click()
                expect(pg.locator('.tour-next')).to_be_enabled()
                expect(pg.locator('.tour-caption small')).to_contain_text('2/6')
                pg.locator('.tour-next').click();expect(pg.locator('.tour-next')).to_be_enabled()
            if index==5 and locale=='en':pg.locator('[data-tour="assistant-launcher"]').click()
            else:pg.locator('.tour-next').click()
        expect(pg.locator('.guided-tour')).to_have_count(0)
        if locale=='en':expect(pg.locator('.assistant-panel')).to_be_visible()
        pg.reload(wait_until='domcontentloaded');expect(pg.locator('.farm-assistant')).to_be_visible()
        expect(pg.locator('.guided-tour')).to_have_count(0)
        pg.locator('.workspace-settings > summary').click();pg.locator('[data-tour="replay"]').click()
        expect(pg.locator('.tour-caption small')).to_contain_text('1/6');c.close()
    for status,old_index in [('active',10),('closed',12)]:
        c,pg=context(legacy={'status':status,'current':old_index,'pending':[6,9],'focus':{}})
        pg.goto(url+'/dashboard/tong-quan',wait_until='domcontentloaded')
        if status=='active':
            expect(pg.locator('.tour-caption small')).to_contain_text('1/6')
            expect(pg.locator('.tour-next')).to_be_enabled()
        else:
            expect(pg.locator('.farm-assistant')).to_be_visible();expect(pg.locator('.guided-tour')).to_have_count(0)
        c.close()
    c,pg=context(skipped=True);pg.goto(url+'/dashboard/tong-quan',wait_until='domcontentloaded')
    expect(pg.locator('.farm-assistant')).to_be_visible();expect(pg.locator('.guided-tour')).to_have_count(0)
    pg.locator('.workspace-settings > summary').click();pg.locator('[data-tour="replay"]').click()
    expect(pg.locator('.tour-caption small')).to_contain_text('1/6')
    c.close();setup.close();browser.close()
assert not errors,errors
assert not writes,writes
result={'status':'passed','checks':['Exactly six steps: Overview, Receiving, Packaging, Packaging form, Finished lots, Mam Mo','VI/EN, mobile/desktop, mini mascot, Back/Finish and real assistant launcher','Old 13-step sessions migrate; closed/skip/replay preserved','Only the actual packaging form is opened; no receiving, QA or dispatch form and no business writes'],'browserErrors':errors,'businessWrites':writes}
(args.output/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
