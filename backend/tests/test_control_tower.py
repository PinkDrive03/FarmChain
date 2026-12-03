"""Control tower over a disposable operational database; no fabricated production data."""
from datetime import timedelta
import uuid
from sqlalchemy import text
import pytest
from app.database import SessionLocal, utcnow, Base
from app.models import HarvestLot
from test_upgrade import client_for
from test_quality_workflow import prepare
from test_farmer_workflow import post


def test_control_scope_metrics_cases_and_policy():
    with client_for("ADMIN") as admin, client_for("FARMER") as farmer, client_for("PACKER") as packer:
        root,raw,finished=prepare(farmer,packer)
        result=admin.get("/api/admin/control/workspace")
        assert result.status_code==200,result.text
        data=result.json()
        assert len([l for l in data['lots'] if l['id'] in {root['id'],raw['id'],finished[0]['id']} and l['isHarvest']])==1
        for metric in data['metrics']:
            assert metric['value']>=0
        assert farmer.get('/api/admin/control/workspace').status_code==403
        assert packer.get('/api/admin/control/cases').status_code==403
        assert admin.post('/api/lots/'+finished[0]['id']+'/qa-review',json={'decision':'APPROVED','reason':'Không được tự phê duyệt chuyên môn','expected_version':finished[0]['version']}).status_code==403
        filtered=admin.get('/api/admin/control/workspace',params={'q':finished[0]['code']}).json()
        assert [l['id'] for l in filtered['lots']]==[finished[0]['id']]
        assert admin.get('/api/admin/control/workspace?start=2026-12-31&end=2026-01-01').status_code==422
        assert admin.get('/api/admin/control/workspace?province=xx').json()['areas']==[]
        orgs=admin.get('/api/admin/control/organizations').json()
        body={'lot_id':finished[0]['id'],'owner_org_id':orgs['items'][0]['id'],'title':'Điều tra hồ sơ thử nghiệm','severity':'HIGH','impact':'Phạm vi xác minh lô thử nghiệm','due_at':(utcnow()+timedelta(days=1)).isoformat(),'reason':'Đối chiếu chuỗi trong kiểm thử'}
        key=str(uuid.uuid4());case=post(admin,'/api/admin/control/cases',body,key=key)
        assert post(admin,'/api/admin/control/cases',body,key=key)==case
        assert admin.put('/api/admin/control/cases/'+case['id'],json={**body,'status':'RESOLVED','expected_version':0}).status_code==409
        response=admin.put('/api/admin/control/cases/'+case['id'],json={**body,'status':'INVESTIGATING','expected_version':1})
        assert response.status_code==200,response.text
        with SessionLocal() as db: assert db.get(HarvestLot,finished[0]['id']).status=='QA_PENDING'
        cases=admin.get('/api/admin/control/cases').json()
        assert any(c['case_id']==case['id'] for c in cases['items'])
        config=admin.get('/api/admin/control/configuration').json()['operations']
        body={'expected_version':config['version'],'values':{'stallHours':48,'receiptLossPercent':7,'processingLossPercent':12},'reason':'Kiểm thử cấu hình có phiên bản'}
        response=admin.put('/api/admin/control/configuration/operations',json=body)
        assert response.status_code==200,response.text
        assert admin.put('/api/admin/control/configuration/operations',json=body).status_code==409
        body.update(expected_version=response.json()['version'],values=config['values'])
        assert admin.put('/api/admin/control/configuration/operations',json=body).status_code==200
        assert admin.get('/api/admin/control/ai').status_code==200
        assert admin.get('/api/admin/control/health').status_code==200
        assert admin.post('/api/admin/control/health/probe').status_code==200
        exported=admin.get('/api/admin/control/export?dataset=lots')
        assert exported.status_code==200
        assert 'password_hash' not in exported.text and finished[0]['code'] in exported.text
        logs=admin.get('/api/admin/control/audit?q=CONTROL_CASE').json()['items']
        assert any(l['recordId']==case['id'] and l['new'] for l in logs)
        event=next(e for e in data['chain'] if e['entityId']==finished[0]['id'])
        assert admin.get('/api/admin/control/blockchain/'+event['eventId']+'/integrity').status_code==200


def test_control_catalog_rbac_and_immutability():
    with client_for('ADMIN') as admin,client_for('FARMER') as farmer:
        response=admin.get('/api/admin/control/catalogs')
        assert response.status_code==200,response.text
        created=post(admin,'/api/admin/control/catalogs/crops',{'name':'Cây kiểm thử '+uuid.uuid4().hex[:8],'detail':'Giống kiểm thử','reason':'Bổ sung danh mục trong test'})
        path='/api/admin/control/catalogs/crops/'+created['id']
        assert admin.patch(path,json={'status':'INACTIVE','expected_status':'ACTIVE','reason':'Ngừng sử dụng trong kiểm thử'}).status_code==200
        assert admin.delete(path).status_code in {404,405}
        assert farmer.patch(path,json={'status':'ACTIVE','expected_status':'INACTIVE','reason':'Thử truy cập trái phép'}).status_code==403
        with SessionLocal() as db:
            with pytest.raises(Exception):
                db.execute(text("UPDATE control_config_version SET reason='tamper'"));db.commit()
            db.rollback()
        users=admin.get('/api/admin/users').json()['items']
        assert all('password' not in str(u).lower() for u in users)
