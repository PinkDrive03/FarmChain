"""QA/Admin tours introduce only their sidebar items and the real Mam Mo launcher."""
import argparse,json
from pathlib import Path
from playwright.sync_api import expect,sync_playwright

parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args();url=args.url.rstrip('/');args.output.mkdir(parents=True,exist_ok=True)
errors=[];writes=[];checks=[]
roles={
 'QA':{'paths':['tong-quan','kiem-duyet','ho-so-qa','tong-quan'],'vi':['Tổng quan','Kiểm định','Hồ sơ chất lượng','Mầm Mơ'],'en':['Overview','Inspection','Quality records','Mam Mo'],'old':16},
 'ADMIN':{'paths':['tong-quan','tai-khoan','vung-trong','giam-sat-chuoi','cai-dat','tong-quan'],'vi':['Tổng quan','Người dùng & tổ chức','Vùng trồng','Giám sát chuỗi','Quản trị hệ thống','Mầm Mơ'],'en':['Overview','Users & organizations','Growing areas','Supply monitoring','System administration','Mam Mo'],'old':12},
}
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',headless=True)
    setup=browser.new_context()
    accounts=setup.request.get(url+'/backend/api/demo/accounts').json()['accounts']
    expect.set_options(timeout=45000)
    for role,definition in roles.items():
        account=next(a for a in accounts if a['role']==role)
        key='farmchain:onboarding:v1:'+account['id']+':'+role
        count=len(definition['paths'])
        def context(width=390,locale='vi',legacy=None,skipped=False):
            c=browser.new_context(viewport={'width':width,'height':900},reduced_motion='reduce')
            r=c.request.post(url+'/backend/api/auth/login',data={'email':account['email'],'password':account['demoPassword']},headers={'Origin':url} if url.startswith('https://') else {})
            assert r.ok,(role,r.status)
            c.add_init_script('localStorage.setItem("farmchain-locale",'+json.dumps(locale)+')')
            if legacy is not None:c.add_init_script('if(!sessionStorage.getItem('+json.dumps(key)+'))sessionStorage.setItem('+json.dumps(key)+','+json.dumps(json.dumps(legacy))+')')
            if skipped:c.add_init_script('localStorage.setItem('+json.dumps(key+':skip')+',"1")')
            pg=c.new_page();pg.set_default_navigation_timeout(120000)
            pg.on('pageerror',lambda e:errors.append(str(e)))
            pg.on('request',lambda r:writes.append(r.url) if r.method not in ['GET','HEAD','OPTIONS'] and '/backend/' in r.url else None)
            return c,pg
        for width,locale in [(390,'vi'),(1440,'en')]:
            c,pg=context(width,locale);pg.goto(url+'/dashboard/tong-quan',wait_until='domcontentloaded')
            expect(pg.locator('#workspace-menu nav a')).to_have_count(count-1)
            for index,path in enumerate(definition['paths']):
                expect(pg.locator('.tour-next')).to_be_enabled()
                expect(pg.locator('.tour-caption small')).to_contain_text(str(index+1)+'/'+str(count))
                expect(pg.locator('#tour-title')).to_have_text(definition[locale][index])
                assert pg.url.endswith('/dashboard/'+path),pg.url
                assert '?' not in pg.url,'No forms, dossiers or advanced tabs should be opened'
                expect(pg.locator('.tour-mascot img')).to_be_visible()
                if index<count-1:expect(pg.locator('.guided-tour')).to_have_attribute('data-target','[data-tour="nav-'+path+'"]')
                pg.wait_for_function("""()=>{const p=document.querySelector('.tour-caption').getBoundingClientRect(),s=document.querySelector('.tour-spotlight').getBoundingClientRect();return p.bottom<=innerHeight+1&&(p.right<=s.left||p.left>=s.right||p.bottom<=s.top||p.top>=s.bottom)}""")
                if index in [0,count-1]:pg.screenshot(path=str(args.output/f'{role.lower()}-{width}-{index+1}.png'))
                if index==1:
                    pg.locator('.tour-caption footer button').first.click();expect(pg.locator('.tour-next')).to_be_enabled()
                    expect(pg.locator('.tour-caption small')).to_contain_text('1/'+str(count))
                    pg.locator('.tour-next').click();expect(pg.locator('.tour-next')).to_be_enabled()
                if index==count-1 and locale=='en':pg.locator('[data-tour="assistant-launcher"]').click()
                elif index==0 and locale=='vi':pg.locator('#workspace-menu [data-tour="nav-tong-quan"]').click()
                else:pg.locator('.tour-next').click()
            expect(pg.locator('.guided-tour')).to_have_count(0)
            if locale=='en':expect(pg.locator('.assistant-panel')).to_be_visible()
            pg.reload(wait_until='domcontentloaded');expect(pg.locator('.farm-assistant')).to_be_visible()
            expect(pg.locator('.guided-tour')).to_have_count(0)
            pg.locator('.workspace-settings > summary').click();pg.locator('[data-tour="replay"]').click()
            expect(pg.locator('.tour-caption small')).to_contain_text('1/'+str(count));c.close()
        for status in ['active','closed']:
            c,pg=context(legacy={'status':status,'current':definition['old']-1,'pending':[8],'focus':{}})
            pg.goto(url+'/dashboard/tong-quan',wait_until='domcontentloaded')
            if status=='active':
                expect(pg.locator('.tour-caption small')).to_contain_text('1/'+str(count))
                expect(pg.locator('.tour-next')).to_be_enabled()
            else:
                expect(pg.locator('.farm-assistant')).to_be_visible();expect(pg.locator('.guided-tour')).to_have_count(0)
            c.close()
        c,pg=context(skipped=True);pg.goto(url+'/dashboard/tong-quan',wait_until='domcontentloaded')
        expect(pg.locator('.farm-assistant')).to_be_visible();expect(pg.locator('.guided-tour')).to_have_count(0)
        pg.locator('.workspace-settings > summary').click();pg.locator('[data-tour="replay"]').click()
        expect(pg.locator('.tour-caption small')).to_contain_text('1/'+str(count))
        c.close();checks.append(role+': '+str(count)+' sidebar/chatbot steps; VI/EN, mobile/desktop, Back, Finish, replay, skip and old-session migration')
        print(checks[-1],flush=True)
    setup.close();browser.close()
assert not errors,errors
assert not writes,writes
result={'status':'passed','checks':checks,'businessWrites':writes,'browserErrors':errors}
(args.output/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
