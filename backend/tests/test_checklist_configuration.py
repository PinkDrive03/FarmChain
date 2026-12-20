"""Internal dossier configuration never substitutes for measured quality results."""
import uuid
from app.checklist_defaults import internal_checklist
from app.database import SessionLocal
from app.models import QAChecklist, QAInspectionReport
from test_upgrade import client_for
from test_harvest_passport_flow import growing, harvest
from test_farmer_workflow import post


def test_empty_crop_checklists_create_select_and_keep_organization_scope():
    with client_for('FARMER') as f,client_for('PACKER') as p,client_for('QA') as other:
        area,season,_=growing(f,'SYNTHETIC checklist crop '+uuid.uuid4().hex[:8])
        root=harvest(f,season)
        raw=post(f,f"/api/farmer/lots/{root['id']}/handovers",{'expected_version':root['version'],'target_org_id':'org-packer','quantity_kg':12})['lot']
        raw=post(p,f"/api/lots/{raw['id']}/receive",{'expected_version':raw['version'],'received_kg':12,'difference_disposition':'UNEXPLAINED','reason':'Synthetic checklist test'},expected=200)['lot']
        post(p,f"/api/qa/lots/{raw['id']}/input-inspection",{'expected_version':raw['version'],'reason':'Synthetic internal dossier inspection'},expected=201)
        workspace=p.get('/api/qa/workspace').json()
        case=next(r for r in workspace['requests'] if r['lot']['id']==raw['id'])
        assert case['lot']['cropTypeId']==area['cropTypeId']
        assert not [c for c in workspace['checklists'] if c['cropTypeId']==area['cropTypeId']]
        accept={'expected_version':case['version'],'reason':'Synthetic accept','assignee_id':p.get('/api/auth/me').json()['user']['id']}
        assert p.post(f"/api/qa/requests/{case['id']}/accept",json=accept).status_code==422
        body=internal_checklist(area['cropTypeId'])
        foreign=post(other,'/api/qa/checklists',body)['checklist']
        assert p.post(f"/api/qa/requests/{case['id']}/accept",json={**accept,'checklist_id':foreign['id']}).status_code==422
        key=uuid.uuid4().hex
        own=post(p,'/api/qa/checklists',body,key=key)['checklist']
        assert post(p,'/api/qa/checklists',body,key=key)['checklist']['id']==own['id']
        assert own['standard']=='Đối chiếu hồ sơ truy xuất nội bộ'
        assert len(own['items'])==3
        assert all(i['definition']['kind']=='DOCUMENT' and not i['definition'].get('threshold') for i in own['items'])
        workspace=p.get('/api/qa/workspace').json()
        assert foreign['id'] not in {c['id'] for c in workspace['checklists']}
        accepted=post(p,f"/api/qa/requests/{case['id']}/accept",{**accept,'checklist_id':own['id']},expected=200)['request']
        assert accepted['checklistId']==own['id'] and accepted['status']!='ISSUED'
        assert accepted['lot']['status']=='RECEIVED'
        with SessionLocal() as db:
            assert db.query(QAChecklist).filter_by(organization_id=own['organizationId'],crop_type_id=area['cropTypeId']).count()==1
            assert db.query(QAInspectionReport).filter_by(inspection_id=case['id']).count()==0
