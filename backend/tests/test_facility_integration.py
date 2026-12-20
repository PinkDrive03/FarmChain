"""One facility, distinct server permissions; real end-to-end API workflow in a temp DB."""
import uuid
from app.database import SessionLocal
from app.models import QAInspectionReport, ChainOutbox
from test_upgrade import client_for
from test_farmer_workflow import post
from test_packer_workflow import source, packaging, classify
from facility_helpers import input_result,issue_result


def package_body(raw,qty=8):
    return {'inputs':[{'lot_id':raw['id'],'quantity_kg':qty,'expected_version':raw['version'],'grade':'A'}],
        'outputs':[packaging(qty)],'output_kind':'FINISHED','note':'SYNTHETIC facility integration test'}


def test_facility_end_to_end_input_packing_qr_dispatch_and_recall():
    with client_for('FARMER') as f,client_for('PACKER') as p,client_for('ADMIN') as a,client_for() as public:
        user=p.get('/api/auth/me').json()['user']
        assert user['roles']==['PACKER','QA'] and user['workspaceRole']=='PACKER'
        root,raw=source(f,p,10,received=9,inspect_input=False)
        assert p.post('/api/batches/transform',json=package_body(raw)).status_code==409
        assert p.post(f"/api/lots/{raw['id']}/qr",json={'expected_version':raw['version']}).status_code==409
        raw=input_result(p,raw)
        assert raw['status']=='RECEIVED'
        finished=post(p,'/api/batches/transform',package_body(raw))['lots'][0]
        assert finished['status']=='APPROVED'
        work=p.get('/api/packer/workspace').json()
        projection=next(l for l in work['lots'] if l['id']==finished['id'])
        code=projection['qr']['code']
        trace=public.get('/api/public/trace/'+code)
        assert trace.status_code==200 and root['id'] in {n['id'] for n in trace.json()['genealogy']['nodes']}
        recipient=work['recipients'][0]['id']
        output=post(p,f"/api/lots/{finished['id']}/dispatch",{'expected_version':finished['version'],'recipient_org_id':recipient,'quantity_kg':2,'unit_count':2,'note':'SYNTHETIC dispatch'},expected=201)
        assert output['lot']['availableKg']==6
        latest=next(l for l in p.get('/api/packer/workspace').json()['lots'] if l['id']==finished['id'])
        recalled=post(p,f"/api/lots/{finished['id']}/recall",{'expected_version':latest['version'],'reason':'SYNTHETIC recall exercise only','action':'RECALLED'},expected=200)
        assert finished['code'] in recalled['affectedCodes']
        assert public.get('/api/public/trace/'+code).json()['recall']['active'] is True
        assert p.post(f"/api/lots/{finished['id']}/dispatch",json={'expected_version':latest['version']+1,'recipient_org_id':recipient,'quantity_kg':1,'unit_count':1,'note':'Blocked dispatch'}).status_code==409
        assert a.get(f"/api/lots/{finished['id']}/genealogy").status_code==200
        with SessionLocal() as db:
            assert db.query(QAInspectionReport).filter_by(lot_id=raw['id'],stage='INPUT').count()==1
            assert db.query(QAInspectionReport).filter_by(lot_id=finished['id'],stage='FINISHED').count()==0
            assert db.query(ChainOutbox).filter_by(entity_id=raw['id'],event_type='INPUT_QA_APPROVED').count()==1


def test_rejected_input_blocks_split_merge_and_legacy_packaging_until_reinspection():
    with client_for('FARMER') as f,client_for('PACKER') as p:
        _,raw=source(f,p,10,inspect_input=False)
        raw=input_result(p,raw,'REJECTED')
        assert p.post('/api/batches/transform',json=package_body(raw)).status_code==409
        assert p.post(f"/api/lots/{raw['id']}/package",json={'expected_version':raw['version'],'packaged_kg':8,'handler_name':'Synthetic tester','steps':'Synthetic packing'}).status_code==409
        retest=post(p,f"/api/qa/lots/{raw['id']}/retest",{'expected_version':raw['version'],'reason':'SYNTHETIC reinspection after corrective action'})['request']
        assert retest['stage']=='INPUT'
        assert p.post('/api/batches/transform',json=package_body(retest['lot'])).status_code==409
        approved=issue_result(p,retest)
        assert post(p,'/api/batches/transform',package_body(approved))['lots'][0]['status']=='APPROVED'
        with SessionLocal() as db:
            assert db.query(QAInspectionReport).filter_by(lot_id=raw['id'],stage='INPUT').count()==2


def test_facility_grants_cannot_be_self_assigned_or_follow_user_to_another_org():
    with client_for('ADMIN') as admin,client_for('FARMER') as f,client_for() as staff:
        email=uuid.uuid4().hex+'@test.invalid';password='Synthetic-only-permission-123!'
        account=post(admin,'/api/admin/users',{'email':email,'password':password,'full_name':'Synthetic facility worker','organization_id':'org-packer','role':'PACKER'})['user']
        post(staff,'/api/auth/login',{'email':email,'password':password},expected=200)
        assert staff.get('/api/auth/me').json()['user']['roles']==['PACKER']

        _,raw=source(f,staff,6,inspect_input=False)
        # A dossier summary is a scoped read; it must not confer inspection rights.
        assert staff.post(f"/api/qa/lots/{raw['id']}/summary",json={}).status_code==200

        assert staff.post('/api/qa/requests/not-a-case/accept',json={'expected_version':1,'reason':'Forbidden test'}).status_code==403
        body={'extra_roles':['QA'],'expected_organization_id':'org-packer','reason':'SYNTHETIC scoped permission grant'}
        assert staff.put(f"/api/admin/users/{account['id']}/facility-roles",json=body).status_code==403
        assert admin.put(f"/api/admin/users/{account['id']}/facility-roles",json=body).status_code==200
        assert staff.get('/api/auth/me').status_code==401
        post(staff,'/api/auth/login',{'email':email,'password':password},expected=200)
        assert staff.get('/api/auth/me').json()['user']['roles']==['PACKER','QA']
        assert admin.patch(f"/api/admin/control/users/{account['id']}/organization",json={'organization_id':'org-enterprise','expected_organization_id':'org-packer','reason':'SYNTHETIC organization move'}).status_code==200
        post(staff,'/api/auth/login',{'email':email,'password':password},expected=200)
        assert staff.get('/api/auth/me').json()['user']['roles']==['PACKER']

        qa_account=post(admin,'/api/admin/users',{'email':uuid.uuid4().hex+'@test.invalid','password':password,'full_name':'Synthetic QA with packing rights','organization_id':'org-packer','role':'QA'})['user']
        assert admin.put(f"/api/admin/users/{qa_account['id']}/facility-roles",json={'extra_roles':['PACKER'],'expected_organization_id':'org-packer','reason':'SYNTHETIC dual facility permissions'}).status_code==200
        post(staff,'/api/auth/login',{'email':qa_account['email'],'password':password},expected=200)
        assert staff.get('/api/auth/me').json()['user']['roles']==['PACKER','QA']
        assert any(item['id']=='input:'+raw['id'] for item in staff.get('/api/assistant/workspace').json()['items'])


def test_input_quality_gates_merge_and_is_inherited_by_split_materials():
    with client_for('FARMER') as f,client_for('PACKER') as p,client_for('ADMIN') as admin:
        _,one=source(f,p,8)
        _,two=source(f,p,6,inspect_input=False)
        body={'inputs':[{'lot_id':l['id'],'quantity_kg':l['availableKg'],'expected_version':l['version'],'grade':'A'} for l in [one,two]],
            'outputs':[{'code':'SYN-RAW-'+uuid.uuid4().hex[:10],'quantity_kg':7},{'code':'SYN-RAW-'+uuid.uuid4().hex[:10],'quantity_kg':7}],
            'output_kind':'RAW','note':'SYNTHETIC split and merge; original input inspection inherited'}
        assert p.post('/api/batches/transform',json=body).status_code==409
        from app.control_tower import projection,drill
        from app.workspace_assistant import feed
        from app.models import UserAccount
        with SessionLocal() as db:
            control=projection(db,db.get(UserAccount,'admin-demo'))
            assert one['id'] in {l['id'] for l in drill(control,'packaging')}
            assert two['id'] not in {l['id'] for l in drill(control,'packaging')}
            assert two['id'] in {l['id'] for l in drill(control,'qa')}
            reminder=next(i for i in feed(db,db.get(UserAccount,'packer-demo'))['items'] if i['id']=='input:'+two['id'])
            assert 'stage=input' in reminder['href'] and reminder['evidence']
        # Detailed assertions use the authoritative lot projection, independent of UI labels.
        views=p.get('/api/packer/workspace').json()['lots']
        assert next(l for l in views if l['id']==one['id'])['availableKg']==8
        assert next(l for l in views if l['id']==two['id'])['inputQuality']['status']=='PENDING'
        two=input_result(p,two)
        body['inputs'][1]['expected_version']=two['version']
        children=post(p,'/api/batches/transform',body)['lots']
        views=p.get('/api/packer/workspace').json()['lots']
        child=next(l for l in views if l['id']==children[0]['id'])
        assert child['inputQuality']['status']=='APPROVED' and child['inputQuality']['inherited']
        assert post(p,'/api/batches/transform',package_body(child,6))['lots'][0]['status']=='APPROVED'
