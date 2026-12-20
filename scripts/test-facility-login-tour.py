"""Check real facility login, per-login tours and permanent opt-out without business writes."""
import argparse,json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',required=True,type=Path)
args=parser.parse_args();base=args.url.rstrip('/');args.output.mkdir(parents=True,exist_ok=True)
errors=[]
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',headless=True)
    context=browser.new_context(viewport={'width':1440,'height':1000},reduced_motion='reduce')
    account=next(a for a in context.request.get(base+'/backend/api/demo/accounts').json()['accounts'] if a['role']=='PACKER')
    page=context.new_page();page.set_default_timeout(60000);page.set_default_navigation_timeout(120000);expect.set_options(timeout=60000)
    page.on('pageerror',lambda e:errors.append(str(e)))
    def login():
        page.goto(base+'/dang-nhap',wait_until='domcontentloaded')
        expect(page.locator('.auth-roles button')).to_have_count(4)
        page.locator('.auth-roles button').filter(has_text=account['roleLabel']).click()
        page.locator('#credentials button[type=submit]').click()
        page.wait_for_url('**/dashboard/tong-quan')
        expect(page.locator('#workspace-menu nav a')).to_have_count(5)
    def first_step():
        expect(page.locator('.guided-tour')).to_have_attribute('data-step-index','0')
        expect(page.locator('.tour-next')).to_be_enabled()
        expect(page.locator('.tour-caption')).to_contain_text('1/8')
    def logout():
        page.locator('#workspace-menu').get_by_role('button',name='Đăng xuất',exact=True).click()
        page.wait_for_url('**/dang-nhap')
    login();first_step()
    try:
        page.locator('.tour-close').click(timeout=15000)
    except Exception:
        page.screenshot(path=str(args.output/'close-error.png'))
        print(page.evaluate("""async()=>{
          const frames=[];
          for(let i=0;i<20;i++){
            await new Promise(requestAnimationFrame);
            frames.push([...document.querySelectorAll('.tour-caption,.tour-close,.tour-spotlight')].map(e=>({box:e.getBoundingClientRect().toJSON(),style:e.getAttribute('style'),display:getComputedStyle(e).display,visibility:getComputedStyle(e).visibility,animations:e.getAnimations().map(a=>a.playState)})));
          }
          return JSON.stringify({tour:document.querySelector('.guided-tour')?.outerHTML,frames});
        }"""),flush=True)
        raise
    expect(page.locator('.guided-tour')).to_have_count(0)
    logout();login();first_step()
    page.locator('.tour-skip').click();expect(page.locator('.guided-tour')).to_have_count(0)
    logout();login();expect(page.locator('main h1')).to_be_visible()
    expect(page.locator('.guided-tour')).to_have_count(0)
    page.locator('.workspace-settings > summary').click()
    page.locator('[data-tour="replay"]').click();first_step()
    page.screenshot(path=str(args.output/'login-tour-replay.png'))
    page.locator('.tour-close').click();logout()
    assert not errors,errors
    context.close();browser.close()
result={'status':'passed','checks':['four role choices','one facility with five tabs','eight-step tour opens again after closing and logging in','permanent skip survives another login','manual replay remains available'],'browserErrors':errors}
(args.output/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
