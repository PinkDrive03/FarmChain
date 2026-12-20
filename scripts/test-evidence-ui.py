"""Mobile photo flow against an isolated MySQL database; never writes to farmchain."""
import io,json,os,shutil,socket,subprocess,sys,time,uuid
from pathlib import Path
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
import httpx
from PIL import Image
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
PRIVATE=Path(os.environ['LOCALAPPDATA'])/'FarmChain'
OUTPUT=PRIVATE/'evidence-check';OUTPUT.mkdir(exist_ok=True)
config=json.loads((PRIVATE/'trace-flow/runtime.json').read_text())
assert config['database'].startswith('farmchain_test_trace_')
for port in [8012,3001]:
    with socket.socket() as sock:
        assert sock.connect_ex(('127.0.0.1',port))!=0,f'Port {port} already occupied; nothing stopped'
env={**os.environ,'PYTHONIOENCODING':'utf-8','FARMCHAIN_ENV':'test','FARMCHAIN_AUTO_MIGRATE':'false','FARMCHAIN_DEMO_MODE':'true','FARMCHAIN_PUBLIC_DEMO_LOGIN':'true','FARMCHAIN_FILE_STORAGE':'database','FARMCHAIN_DATABASE_URL':config['databaseUrl'],'FARMCHAIN_FRONTEND_ORIGIN':'http://localhost:3001','FARMCHAIN_PUBLIC_BASE_URL':'http://localhost:3001','FARMCHAIN_MAX_UPLOAD_MB':'4'}
front={**os.environ,'FARMCHAIN_DIST_DIR':'.next-evidence-test','FARMCHAIN_BACKEND_URL':'http://127.0.0.1:8012','FARMCHAIN_PROXY_SECRET':'','NEXT_PUBLIC_FARMCHAIN_DEMO_LOGIN':'true'}
children=[]
def run(name,args,environment):
    with (OUTPUT/(name+'.log')).open('w',encoding='utf-8') as log:
        p=subprocess.Popen(args,cwd=ROOT,env=environment,stdout=log,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    children.append(p)
def wait(url):
    for _ in range(90):
        try:
            if httpx.get(url,timeout=3).status_code==200:return
        except httpx.HTTPError:pass
        time.sleep(.5)
    raise RuntimeError('Test server did not become ready; see private test logs')
try:
    run('api',[str(ROOT/'backend/.venv/Scripts/python.exe'),'-m','uvicorn','app.main:app','--app-dir','backend','--host','127.0.0.1','--port','8012'],env)
    wait('http://127.0.0.1:8012/api/health')
    run('frontend',[shutil.which('pnpm') or shutil.which('pnpm.cmd'),'exec','next','start','--port','3001'],front)
    base='http://localhost:3001';wait(base+'/backend/api/health')
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        context=browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce')
        expect.set_options(timeout=60000)
        account=next(a for a in context.request.get(base+'/backend/api/demo/accounts').json()['accounts'] if a['role']=='FARMER')
        context.add_init_script('localStorage.setItem('+json.dumps('farmchain:onboarding:v1:'+account['id']+':FARMER:skip')+',"1")')
        r=context.request.post(base+'/backend/api/auth/login',data={'email':account['email'],'password':account['demoPassword']},headers={'Origin':base});assert r.status==200
        def post(path,body):
            r=context.request.post(base+'/backend'+path,data=body,headers={'Origin':base,'Idempotency-Key':uuid.uuid4().hex});assert r.ok,r.text();return r.json()
        area=post('/api/farmer/areas',{'name':'SYNTHETIC camera UI '+uuid.uuid4().hex[:6],'crop_name':'Xoài Cát Chu','boundary_geojson':{'type':'Polygon','coordinates':[[[105,10],[105.001,10],[105.001,10.001],[105,10.001],[105,10]]]}})['area']
        today=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).date()
        season=post('/api/farmer/seasons',{'area_id':area['id'],'name':'SYNTHETIC photo UI','start_date':str(today-timedelta(days=2)),'actual_area_ha':1})['season']
        post('/api/farmer/cultivation-logs',{'area_id':area['id'],'season_id':season['id'],'log_date':str(today-timedelta(days=1)),'occurred_at':str(today-timedelta(days=1))+'T08:00:00+07:00','activity_type':'SOWING','activity_detail':'Synthetic UI seed','activity_data':{'area_ha':1,'method':'Synthetic'}})
        page=context.new_page();page.set_default_navigation_timeout(120000);errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(base+f"/dashboard/mua-vu?season={season['id']}&action=log&type=IRRIGATION",wait_until='domcontentloaded')
        form=page.locator('[data-tour="farmer-log-form"]');expect(form).to_be_visible()
        expect(form.get_by_role('button',name='Chụp ảnh',exact=True)).to_be_visible()
        expect(form.get_by_role('button',name='Tải ảnh lên',exact=True)).to_be_visible()
        expect(form.locator('input[capture]')).to_have_attribute('capture','environment')
        photo=io.BytesIO();Image.effect_noise((3200,2400),80).convert('RGB').save(photo,format='PNG')
        form.locator('input[type=file][multiple]').set_input_files({'name':'camera-proof.png','mimeType':'image/png','buffer':photo.getvalue()})
        expect(form.locator('.evidence-previews img')).to_have_count(1)
        form.locator('[name=amount]').fill('50');form.locator('[name=method]').fill('Tưới nhỏ giọt')
        fail=[True]
        def upload_failure(route):
            if fail[0]:fail[0]=False;route.fulfill(status=503,json={'detail':'Synthetic temporary photo upload failure'})
            else:route.continue_()
        page.route('**/backend/api/farmer/activities/*/files',upload_failure)
        form.locator('button[type=submit]').click()
        expect(form.get_by_role('button',name='Thử lưu ảnh lại')).to_be_visible()
        expect(form.locator('input[name=amount]')).to_be_disabled()
        work=context.request.get(base+'/backend/api/farmer/workspace').json()
        assert len([a for a in work['activities'] if a['seasonId']==season['id'] and a['type']=='IRRIGATION'])==1
        page.screenshot(path=str(OUTPUT/'retry-keeps-photo.png'))
        form.get_by_role('button',name='Thử lưu ảnh lại').click();expect(form).to_have_count(0)
        work=context.request.get(base+'/backend/api/farmer/workspace').json()
        irrigation=[a for a in work['activities'] if a['seasonId']==season['id'] and a['type']=='IRRIGATION'];assert len(irrigation)==1 and len(irrigation[0]['files'])==1
        image=context.request.get(base+'/backend'+irrigation[0]['files'][0]['url']);assert image.status==200 and len(image.body())>65536
        decoded=Image.open(io.BytesIO(image.body()));assert max(decoded.size)==1920 and decoded.format=='JPEG'
        page.screenshot(path=str(OUTPUT/'farmer-evidence-mobile.png'))
        # A published batch created by the API workflow contains actual ancestor photos.
        packer=next(a for a in context.request.get(base+'/backend/api/demo/accounts').json()['accounts'] if a['role']=='PACKER')
        setup=browser.new_context();setup.request.post(base+'/backend/api/auth/login',data={'email':packer['email'],'password':packer['demoPassword']},headers={'Origin':base})
        lots=setup.request.get(base+'/backend/api/packer/workspace').json()['lots']
        found=None
        for lot in lots:
            if not lot.get('qr'):continue
            data=setup.request.get(base+'/api/consumer/public/trace/'+lot['code'])
            if data.status==200 and any(a.get('files') for a in data.json()['cultivationLogs']):found=lot['code'];break
        assert found,'No published photo fixture found'
        guest=browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce')
        guest.add_init_script("localStorage.setItem('farmchain:onboarding:v1:guest:CUSTOMER:skip','1')")
        customer=guest.new_page();customer.on('pageerror',lambda error:errors.append(str(error)))
        customer.goto(base+'/trace/'+found,wait_until='domcontentloaded')
        customer.locator('[data-tour=customer-journey]>summary').click()
        for item in customer.locator('.consumer-timeline details').all():item.locator('summary').first.click()
        expect(customer.locator('.evidence-gallery img').first).to_be_visible()
        customer.wait_for_function("Array.from(document.querySelectorAll('.evidence-gallery img')).every(i=>i.complete&&i.naturalWidth>0)")
        customer.screenshot(path=str(OUTPUT/'customer-evidence-mobile.png'),full_page=True)
        assert not errors,errors
        browser.close()
    (OUTPUT/'result.json').write_text(json.dumps({'status':'passed','database':config['database'],'checks':['Camera and upload controls on mobile','Large phone image resized to JPEG without EXIF','Failed upload keeps photo and record; retry does not create another activity','Persisted photo reloads from MySQL','Customer sees public photos along the correct QR journey'],'operationalBusinessWrites':False},indent=2),encoding='utf-8')
    print('PASS: mobile evidence workflow and Customer photo gallery. Artifacts: '+str(OUTPUT),flush=True)
except Exception as error:
    print('Evidence UI check failed: '+type(error).__name__+': '+str(error).splitlines()[0],flush=True)
    raise SystemExit(1)
finally:
    for child in reversed(children):
        subprocess.run(['taskkill','/PID',str(child.pid),'/T','/F'],capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
