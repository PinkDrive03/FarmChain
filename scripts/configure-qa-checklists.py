"""Explicit QA configuration through the existing API; no inspection results or thresholds."""
import argparse,json,sys
from pathlib import Path
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app.checklist_defaults import internal_checklist

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--url',required=True);parser.add_argument('--apply',action='store_true');args=parser.parse_args()
base=args.url.rstrip('/');assert base.startswith('https://') or base.startswith('http://127.0.0.1:')
with httpx.Client(base_url=base,timeout=60) as client:
    accounts=client.get('/backend/api/demo/accounts').raise_for_status().json()['accounts']
    actor=next(a for a in accounts if a['role']=='PACKER')
    client.post('/backend/api/auth/login',json={'email':actor['email'],'password':actor['demoPassword']},headers={'Origin':base}).raise_for_status()
    try:
        user=client.get('/backend/api/auth/me').raise_for_status().json()['user']
        assert 'QA' in user.get('roles',[]),'Current facility account does not hold QA permissions'
        workspace=client.get('/backend/api/qa/workspace').raise_for_status().json()
        results=[]
        for crop in workspace['crops']:
            eligible=[c for c in workspace['checklists'] if c['cropTypeId']==crop['id'] and c['status']=='ACTIVE' and c['organizationId'] in {None,user['organizationId']} and c['items']]
            if eligible:
                results.append({'crop':crop['name'],'action':'kept_existing'});continue
            if not args.apply:
                results.append({'crop':crop['name'],'action':'would_create_internal_document_checklist'});continue
            response=client.post('/backend/api/qa/checklists',json=internal_checklist(crop['id']),headers={'Origin':base,'Idempotency-Key':'internal-dossier-v1-'+crop['id']})
            response.raise_for_status();check=response.json()['checklist']
            assert all(c['definition'].get('kind')=='DOCUMENT' and not c['definition'].get('threshold') for c in check['items'])
            results.append({'crop':crop['name'],'action':'created_internal_document_checklist','id':check['id'],'criteria':len(check['items'])})
        print(json.dumps({'mode':'apply' if args.apply else 'preview','results':results},ensure_ascii=False,indent=2))
    finally:
        client.post('/backend/api/auth/logout',json={},headers={'Origin':base})
