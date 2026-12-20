"""Run the existing full browser workflow on dev UI with a separate MySQL API."""
import json,os,runpy,subprocess,sys,time
from pathlib import Path
import httpx
from playwright.sync_api import APIRequestContext,Browser,BrowserContext

ROOT=Path(__file__).resolve().parents[1]
PRIVATE=Path(os.environ['LOCALAPPDATA'])/'FarmChain'
OUT=PRIVATE/'finished-qr-check';OUT.mkdir(exist_ok=True)
config=json.loads((PRIVATE/'trace-flow/runtime.json').read_text())
assert config['database'].startswith('farmchain_test_trace_')
BASE='http://localhost:3000';API='http://127.0.0.1:8012'
env={**os.environ,'FARMCHAIN_DATABASE_URL':config['databaseUrl'],'FARMCHAIN_ENV':'test','FARMCHAIN_DEMO_MODE':'true','FARMCHAIN_PUBLIC_DEMO_LOGIN':'true','FARMCHAIN_AUTO_MIGRATE':'false','FARMCHAIN_FILE_STORAGE':'database','FARMCHAIN_FRONTEND_ORIGIN':BASE,'FARMCHAIN_PUBLIC_BASE_URL':BASE,'PYTHONIOENCODING':'utf-8'}
with (OUT/'api.log').open('w',encoding='utf-8') as log:
    child=subprocess.Popen([str(ROOT/'backend/.venv/Scripts/python.exe'),'-m','uvicorn','app.main:app','--app-dir','backend','--host','127.0.0.1','--port','8012'],cwd=ROOT,env=env,stdout=log,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))

def rewrite(url):
    if isinstance(url,str):
        if url.startswith(BASE+'/backend/'):return API+url[len(BASE+'/backend'):]
        if url.startswith(BASE+'/api/consumer/'):return API+'/api'+url[len(BASE+'/api/consumer'):]
    return url

try:
    for _ in range(80):
        try:
            if httpx.get(API+'/api/health',timeout=3).status_code==200:break
        except httpx.HTTPError:pass
        time.sleep(.5)
    else:raise RuntimeError('Isolated API not ready')
    for method in ['get','post','put','delete','patch','fetch']:
        original=getattr(APIRequestContext,method)
        def wrapped(self,url,*args,_original=original,**kwargs):
            return _original(self,rewrite(url),*args,**kwargs)
        setattr(APIRequestContext,method,wrapped)
    create_context=Browser.new_context
    close_context=BrowserContext.close
    def close_after_routes(self,*args,**kwargs):
        self.unroute_all(behavior='wait')
        return close_context(self,*args,**kwargs)
    BrowserContext.close=close_after_routes
    def context_with_api(self,*args,**kwargs):
        context=create_context(self,*args,**kwargs)
        def forward(route):
            headers={'Origin':BASE}
            for key in ['content-type','idempotency-key','accept-language']:
                if key in route.request.headers:headers[key]=route.request.headers[key]
            response=context.request.fetch(rewrite(route.request.url),method=route.request.method,data=route.request.post_data_buffer,headers=headers)
            route.fulfill(response=response)
        context.route('**/backend/api/**',forward)
        context.route('**/api/consumer/**',forward)
        return context
    Browser.new_context=context_with_api
    sys.argv=['scripts/test-facility-ui.py','--url',BASE,'--output',str(OUT)]
    runpy.run_path(str(ROOT/'scripts/test-facility-ui.py'),run_name='__main__')
except Exception as error:
    print('Facility browser check:',type(error).__name__,str(error).splitlines()[0],flush=True)
    raise SystemExit(1)
finally:
    if child.poll() is None:subprocess.run(['taskkill','/PID',str(child.pid),'/T','/F'],capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
