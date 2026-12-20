from facility_helpers import input_result
"""Real API chain to public customer records; all fixtures live in the temporary test DB."""
import uuid
import io
from datetime import timedelta
from pathlib import Path
from sqlalchemy import select
from app.database import SessionLocal, Base, utcnow
from app.models import ConsumerFeedback, PublicFieldRule, PlantingArea, CropSeason, Notification
from app.farming import today
from test_upgrade import client_for
from test_packer_workflow import source, classify, packaging
from test_quality_workflow import accept, save, decide
from test_farmer_workflow import post


def published(farmer,packer,qa):
    root,raw=source(farmer,packer,8)
    raw=classify(packer,raw)
    lot=post(packer,'/api/batches/transform',{'inputs':[{'lot_id':raw['id'],'quantity_kg':8,'expected_version':raw['version']}],'outputs':[packaging(8)],'output_kind':'FINISHED','require_finished_inspection':True,'note':'Customer integration fixture'})['lots'][0]
    post(packer,f"/api/packer/lots/{lot['id']}/submit-qa",{'expected_version':lot['version'],'qa_org_id':'org-enterprise','note':'QA kiểm tra hồ sơ mẫu tích hợp'},expected=200)
    c=accept(qa,lot['id']);c=save(qa,c);decide(qa,c)
    return root,lot


def test_public_customer_qr_feedback_privacy_and_live_recall(tmp_path):
    with client_for('FARMER') as f,client_for('PACKER') as p,client_for('QA') as q,client_for('ADMIN') as a,client_for('CUSTOMER') as user,client_for() as guest:
        root,lot=published(f,p,q)
        path='/api/public/trace/'+lot['code']
        r=guest.get(path);assert r.status_code==200,r.text
        passport=r.json()
        assert passport['checkedAt'] and passport['growingAreas'][0]['organization']
        assert passport['blockchain']['integrated'] is False
        assert all(e['txHash'] is None for e in passport['blockchain']['events'])
        assert all('payload' not in e and 'actorId' not in e for e in passport['timeline'])
        assert 'password_hash' not in r.text and 'handler' not in (passport['packaging'] or {})
        svg=guest.get(path+'/qr.svg');assert svg.status_code==200
        import qrcode
        # The same canonical URI encoded by the Packer SVG, rendered as PNG for actual jsQR decoding.
        png=tmp_path/'customer-real-db-qr.png';qrcode.make(passport['traceUrl']).save(png)
        from PIL import Image
        photo=io.BytesIO();Image.new('RGB',(24,24),'green').save(photo,format='PNG')
        image=q.post('/api/lots/'+lot['id']+'/files',files={'file':('test-product.png',photo.getvalue(),'image/png')},data={'document_type':'PRODUCT_IMAGE','is_public':'true'})
        assert image.status_code==201,image.text
        passport=guest.get(path).json()
        document=next(d for d in passport['documents'] if d['type']=='PRODUCT_IMAGE')
        assert guest.get(document['url']).status_code==200
        private=q.post('/api/lots/'+lot['id']+'/files',files={'file':('private-test.png',photo.getvalue(),'image/png')},data={'document_type':'EVIDENCE','is_public':'false'})
        assert private.status_code==201
        assert guest.get(path+'/files/'+private.json()['id']).status_code==404
        im=Image.open(png).convert('RGBA');raw=tmp_path/'pixels.rgba';raw.write_bytes(im.tobytes())
        import subprocess
        project=Path(__file__).resolve().parents[2]
        script="const fs=require('fs'),qr=require('jsqr');const b=fs.readFileSync(process.argv[1]);const r=qr(new Uint8ClampedArray(b),Number(process.argv[2]),Number(process.argv[3]));if(!r)process.exit(2);process.stdout.write(r.data);"
        decoded=subprocess.run(['node','-e',script,str(raw),str(im.width),str(im.height)],cwd=project,capture_output=True,text=True,check=True)
        assert decoded.stdout==passport['traceUrl']
        assert guest.get('/api/public/trace/QR-DOES-NOT-EXIST').status_code==404
        pending=post(f,'/api/lots',{'code':'PRIVATE-'+uuid.uuid4().hex[:8],'name':'Private fixture','crop':'Xoài Cát Chu','growing_area_id':'area-cl-02','quantity_kg':3,'harvest_date':str(today()-timedelta(days=1))})['lot']
        assert guest.get('/api/public/trace/'+pending['code']).status_code==403
        for question in ['Sản phẩm này được trồng ở đâu?','Ai sản xuất?','Thu hoạch khi nào?','Đã trải qua các công đoạn nào?','Kết quả kiểm định như thế nào?','Chứng nhận nào đang có hiệu lực?','Dữ liệu đã được Blockchain xác minh chưa?','Sản phẩm có bị thu hồi không?']:
            answer=guest.post(path+'/assistant',json={'question':question})
            assert answer.status_code==200 and answer.json()['answer'] and answer.json()['references'],answer.text
        unavailable=guest.post(path+'/assistant',json={'question':'Hãy dự đoán giá nông sản năm sau và cam kết an toàn'}).json()
        assert unavailable['status']=='AI_UNAVAILABLE' and unavailable['answer'] is None
        receipt=user.post(path+'/feedback',json={'feedback_type':'TRACEABILITY','description':'Phản ánh QR trong bộ test, không phải khiếu nại thực tế'})
        assert receipt.status_code==201,receipt.text
        token=receipt.json()['trackingCode'];fid=receipt.json()['id']
        with SessionLocal() as db:
            row=db.get(ConsumerFeedback,fid);assert row.tracking_digest!=token and row.submitted_by
            assert db.query(Notification).filter_by(feedback_id=fid).count()>0
        assert guest.post('/api/public/feedback/status',json={'tracking_code':'X'*43}).status_code==404
        assert user.get('/api/customer/feedback').json()['items'][0]['id']==fid
        assert f.get('/api/feedback/inbox').status_code==403
        assert guest.get('/api/feedback/inbox').status_code==401
        item=next(i for i in q.get('/api/feedback/inbox').json()['items'] if i['id']==fid)
        response=q.patch('/api/feedback/'+fid,json={'status':'RESOLVED','public_response':'Đã đối chiếu hồ sơ thử nghiệm','reason':'Ghi chú nội bộ không công khai','expected_version':item['version']})
        assert response.status_code==200,response.text
        checked=guest.post('/api/public/feedback/status',json={'tracking_code':token}).json()
        assert checked['status']=='RESOLVED' and 'nội bộ' not in str(checked)
        fresh=p.get('/api/lots/'+lot['id']).json()['lot']
        post(a,f"/api/lots/{lot['id']}/recall",{'expected_version':fresh['version'],'action':'RECALLED','reason':'Thu hồi fixture trong bài kiểm thử'},expected=200)
        assert guest.get(path).json()['recall']['active'] is True
        assert guest.get(path).headers['cache-control']=='no-store'
        assert guest.get(path+'/qr.svg').status_code==200
        answer=guest.post(path+'/assistant',json={'question':'Sản phẩm có bị thu hồi không?'}).json()
        assert 'THU HỒI' in answer['answer']


def test_public_merge_keeps_all_origins_and_hides_location():
    with client_for('FARMER') as f,client_for('PACKER') as p,client_for('QA') as q,client_for() as guest:
        root,one=source(f,p,5);one=classify(p,one)
        # Second existing farm/season fixture, then normal Farmer -> Packer APIs for all lot operations.
        aid='area-public-'+uuid.uuid4().hex[:8];sid='season-public-'+uuid.uuid4().hex[:8]
        with SessionLocal() as db:
            area=db.get(PlantingArea,'area-cl-02');values={c.name:getattr(area,c.name) for c in PlantingArea.__table__.columns};values.update(area_id=aid,area_name='Nguồn thứ hai trong test')
            db.add(PlantingArea(**values));db.flush()
            original=db.query(CropSeason).filter_by(area_id='area-cl-02').first();values={c.name:getattr(original,c.name) for c in CropSeason.__table__.columns};values.update(season_id=sid,area_id=aid);db.add(CropSeason(**values));db.commit()
        post(f,'/api/farmer/cultivation-logs',{'area_id':aid,'season_id':sid,'log_date':str(today()-timedelta(days=2)),'occurred_at':str(today()-timedelta(days=2))+'T08:00:00+07:00','activity_type':'IRRIGATION','activity_detail':'Nhật ký nguồn thứ hai trong test','activity_data':{'amount':10,'unit':'m3','method':'Tưới gốc thử nghiệm','area_ha':0.01}})
        lot=post(f,'/api/lots',{'code':'MULTI-'+uuid.uuid4().hex[:8],'name':'Lô gốc thứ hai','crop':'Xoài Cát Chu','growing_area_id':aid,'quantity_kg':5,'harvest_date':str(today()-timedelta(days=1))})['lot']
        target=f.get('/api/farmer/workspace').json()['packers'][0]['id']
        child=post(f,f"/api/farmer/lots/{lot['id']}/handovers",{'expected_version':lot['version'],'target_org_id':target,'quantity_kg':5})['lot']
        two=post(p,f"/api/lots/{child['id']}/receive",{'expected_version':child['version'],'received_kg':5,'difference_disposition':'UNEXPLAINED','reason':'Đối chiếu test nguồn thứ hai','location':'TEST'},expected=200)['lot'];two=input_result(p,two);two=classify(p,two)
        finished=post(p,'/api/batches/transform',{'inputs':[{'lot_id':l['id'],'quantity_kg':5,'expected_version':l['version']} for l in [one,two]],'outputs':[packaging(10)],'output_kind':'FINISHED','require_finished_inspection':True,'note':'Gộp hai nguồn thực trong database tạm'})['lots'][0]
        post(p,f"/api/packer/lots/{finished['id']}/submit-qa",{'expected_version':finished['version'],'qa_org_id':'org-enterprise','note':'Kiểm tra truy xuất hai vùng'},expected=200)
        case=accept(q,finished['id']);case=save(q,case);decide(q,case)
        public=guest.get('/api/public/trace/'+finished['code']).json()
        assert {a['code'] for a in public['growingAreas']}=={'area-cl-02',aid}
        with SessionLocal() as db:
            rule=db.query(PublicFieldRule).filter_by(entity_type='PLANTING_AREA',field_path='boundary_geojson').first()
            old=rule.is_public if rule else None
        with client_for('ADMIN') as admin:
            r=admin.put('/api/admin/public-field-rules',json={'entity_type':'PLANTING_AREA','field_path':'boundary_geojson','is_public':False});assert r.status_code==200,r.text
        try:
            public=guest.get('/api/public/trace/'+finished['code']).json()
            assert len(public['growingAreas'])==2 and all(a['boundaryGeojson'] is None for a in public['growingAreas'])
        finally:
            with SessionLocal() as db:
                query=db.query(PublicFieldRule).filter_by(entity_type='PLANTING_AREA',field_path='boundary_geojson')
                if old is None:query.delete()
                else:query.update({'is_public':old})
                db.commit()
