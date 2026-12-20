"""Exercise real cultivation records on the dev UI using an isolated MySQL API."""
import json,os,subprocess,sys,time
from pathlib import Path
import httpx
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
PRIVATE=Path(os.environ['LOCALAPPDATA'])/'FarmChain'
OUT=PRIVATE/'packer-log-check';OUT.mkdir(exist_ok=True)
config=json.loads((PRIVATE/'trace-flow/runtime.json').read_text())
assert config['database'].startswith('farmchain_test_trace_')
base='http://localhost:3000';api='http://127.0.0.1:8012'
env={**os.environ,'FARMCHAIN_DATABASE_URL':config['databaseUrl'],'FARMCHAIN_ENV':'test','FARMCHAIN_DEMO_MODE':'true','FARMCHAIN_PUBLIC_DEMO_LOGIN':'true','FARMCHAIN_AUTO_MIGRATE':'false','FARMCHAIN_FILE_STORAGE':'database','PYTHONIOENCODING':'utf-8'}
assert httpx.get(base,timeout=60).status_code==200
with (OUT/'api-test.log').open('w',encoding='utf-8') as log:
    process=subprocess.Popen([str(ROOT/'backend/.venv/Scripts/python.exe'),'-m','uvicorn','app.main:app','--app-dir','backend','--host','127.0.0.1','--port','8012'],cwd=ROOT,env=env,stdout=log,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
try:
    for _ in range(80):
        try:
            if httpx.get(api+'/api/health',timeout=3).status_code==200:break
        except httpx.HTTPError:pass
        time.sleep(.5)
    else:raise RuntimeError('Isolated API not ready')
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        c=browser.new_context(viewport={'width':1440,'height':1000},reduced_motion='reduce');expect.set_options(timeout=60000)
        account=next(a for a in c.request.get(api+'/api/demo/accounts').json()['accounts'] if a['role']=='PACKER')
        assert c.request.post(api+'/api/auth/login',data={'email':account['email'],'password':account['demoPassword']}).status==200
        c.add_init_script('localStorage.setItem('+json.dumps('farmchain:onboarding:v1:'+account['id']+':PACKER:skip')+',"1")')
        lots=c.request.get(api+'/api/packer/workspace').json()['lots'];chosen=None
        for lot in lots:
            if lot['kind']!='FINISHED':continue
            detail=c.request.get(api+'/api/lots/'+lot['id']+'/workflow-details').json()
            if any(a.get('files') for a in detail['activities']):chosen=lot;break
        assert chosen
        reads={'workspace':0,'detail':0};fail_detail=[False];writes=[];errors=[]
        def route_request(route):
            path=route.request.url.split('/backend',1)[1]
            if route.request.method not in ['GET','HEAD']:
                writes.append(path);route.abort();return
            if path.endswith('/genealogy'):
                route.fulfill(status=503,json={'detail':'Synthetic genealogy outage'});return
            if path.endswith('/workflow-details'):
                reads['detail']+=1
                if fail_detail[0]:route.fulfill(status=503,json={'detail':'Synthetic journal timeout'});return
            if path=='/api/packer/workspace':reads['workspace']+=1
            result=c.request.get(api+path)
            route.fulfill(response=result)
        c.route('**/backend/api/**',route_request)
        page=c.new_page();page.set_default_navigation_timeout(120000);page.on('pageerror',lambda error:errors.append(str(error)))
        url=base+'/dashboard/kho-thanh-pham?lot='+chosen['id'];page.goto(url,wait_until='domcontentloaded')
        journal=page.locator('[data-testid=packer-cultivation-logs]');expect(journal).to_be_visible()
        expect(journal.get_by_role('row').first).to_contain_text('Chi tiết thực hiện')
        expect(journal.locator('.evidence-gallery img').first).to_be_visible()
        page.wait_for_function("Array.from(document.querySelectorAll('[data-testid=packer-cultivation-logs] img')).every(i=>i.complete&&i.naturalWidth>0)")
        assert 'lotId:' not in journal.inner_text() and 'area_ha:' not in journal.inner_text()
        expect(page.locator('.packer-detail [role=alert]').filter(has_text='Synthetic genealogy outage')).to_have_count(1)
        page.screenshot(path=str(OUT/'desktop-journal.png'),full_page=True)
        page.set_viewport_size({'width':390,'height':844});expect(journal).to_be_visible();page.screenshot(path=str(OUT/'mobile-journal.png'),full_page=True)
        fail_detail[0]=True;page.reload(wait_until='domcontentloaded')
        error=page.locator('.packer-detail .farm-message.error');expect(error).to_contain_text('Synthetic journal timeout')
        fail_detail[0]=False
        error.get_by_role('button',name='Thử lại',exact=True).click();expect(journal).to_be_visible()
        assert reads['detail']>=3 and not writes and not errors,(reads,writes,errors)
        browser.close()
    (OUT/'result.json').write_text(json.dumps({'status':'passed','database':config['database'],'checks':['Cultivation records visible without expanding a section','Readable VI labels instead of technical keys','Private source photos load for authorized facility on a finished lot','Desktop and mobile','Genealogy failure does not block journal','Journal timeout can be retried'],'businessWrites':writes},indent=2),encoding='utf-8')
    print('PASS: facility journal, photos, mobile, independent graph error and retry.',flush=True)
except Exception as error:
    print('Packer journal UI failed:',type(error).__name__,str(error).splitlines()[0],flush=True)
    raise SystemExit(1)
finally:
    if process.poll() is None:subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
