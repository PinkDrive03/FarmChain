"""Synthetic fixtures exercise the same persisted chain used by all production roles."""
import uuid
import pytest
from datetime import timedelta
from app.database import SessionLocal
from app.models import PlantingArea,HarvestLot,QRCode
from app.farming import today
from test_upgrade import client_for
from test_farmer_workflow import post,record
from test_packer_workflow import packaging
from facility_helpers import input_result,issue_result


def growing(farmer,crop='Xoài Cát Chu'):
    area=post(farmer,'/api/farmer/areas',{'name':'SYNTHETIC orchard '+uuid.uuid4().hex[:7],'crop_name':crop,'boundary_geojson':{'type':'Polygon','coordinates':[[[105,10],[105.001,10],[105.001,10.001],[105,10.001],[105,10]]]}})['area']
    body={'area_id':area['id'],'name':'SYNTHETIC complete trace season','start_date':str(today()-timedelta(days=10)),'actual_area_ha':1}
    season=post(farmer,'/api/farmer/seasons',body)['season']
    record(farmer,area,season,'SOWING',{'method':'SYNTHETIC row planting','area_ha':1},days=9)
    record(farmer,area,season,'IRRIGATION',{'amount':500,'unit':'lít','method':'SYNTHETIC drip','area_ha':1})
    record(farmer,area,season,'FERTILIZER',{'product':'SYNTHETIC organic fertilizer','amount':20,'unit':'kg','method':'Bón gốc','area_ha':1})
    return area,season,body


def harvest(f,season,quantity=12,complete=True,key=None):
    return post(f,f"/api/farmer/seasons/{season['id']}/harvests",{'harvest_date':str(today()),'quantity':quantity,'unit':'kg','initial_quality':'Loại 1','complete_season':complete},key=key)['lot']


def test_final_harvest_is_atomic_idempotent_and_hides_only_active_map():
    with client_for('FARMER') as f:
        area,s,body=growing(f)
        partial=harvest(f,s,4,False)
        w=f.get('/api/farmer/workspace').json()
        assert next(a for a in w['areas'] if a['id']==area['id'])['showOnCultivationMap']
        task=post(f,f"/api/farmer/seasons/{s['id']}/tasks",{'activity_type':'IRRIGATION','title':'SYNTHETIC future irrigation','planned_at':str(today()+timedelta(days=2))+'T08:00:00+07:00'})['task']
        key=uuid.uuid4().hex;final=harvest(f,s,8,key=key)
        assert harvest(f,s,8,key=key)['id']==final['id']
        w=f.get('/api/farmer/workspace').json();closed=next(x for x in w['seasons'] if x['id']==s['id'])
        assert closed['status']=='COMPLETED' and closed['harvestedKg']==12 and closed['harvestCount']==2
        assert not next(a for a in w['areas'] if a['id']==area['id'])['showOnCultivationMap']
        assert next(t for t in w['tasks'] if t['id']==task['id'])['status']=='CANCELLED'
        assert {partial['id'],final['id']}.issubset({l['id'] for l in w['lots']})
        with SessionLocal() as db:
            assert db.get(PlantingArea,area['id']).boundary_geojson==area['boundaryGeojson']
        denied=f.post(f"/api/farmer/seasons/{s['id']}/harvests",json={'harvest_date':str(today()),'quantity':1,'initial_quality':'Loại 1','complete_season':True})
        assert denied.status_code in {409,422}
        post(f,'/api/farmer/seasons',{**body,'name':'SYNTHETIC next season','start_date':str(today())})
        assert next(a for a in f.get('/api/farmer/workspace').json()['areas'] if a['id']==area['id'])['showOnCultivationMap']


@pytest.mark.parametrize('crop',['Xoài Cát Chu','SYNTHETIC unregistered crop'])
def test_completed_harvest_handover_receiving_inspections_qr_and_public_details(crop):
    with client_for('FARMER') as f,client_for('PACKER') as p,client_for('ADMIN') as admin,client_for() as public:
        area,s,_=growing(f,crop);root=harvest(f,s)
        if crop.startswith('SYNTHETIC'):
            post(admin,'/api/admin/checklists',{'crop_type_id':area['cropTypeId'],'criteria':['SYNTHETIC document and provenance check; no laboratory safety threshold']})
        transfer=post(f,f"/api/farmer/lots/{root['id']}/handovers",{'expected_version':root['version'],'target_org_id':'org-packer','quantity_kg':12})['lot']
        work=p.get('/api/packer/workspace').json();pending=next(l for l in work['lots'] if l['id']==transfer['id'])
        assert pending['status']=='HANDOVER_PENDING' and pending['availableKg']==0
        assert pending['origins'][0]['areaId']==area['id']
        raw=post(p,f"/api/lots/{transfer['id']}/receive",{'expected_version':transfer['version'],'received_kg':11,'difference_disposition':'LOSS','reason':'SYNTHETIC scale discrepancy','location':'SYNTHETIC receiving'},expected=200)['lot']
        output=packaging(10);output['packaging']['grade']='Loại 2'
        pack={'inputs':[{'lot_id':raw['id'],'quantity_kg':11,'expected_version':raw['version'],'grade':'Loại 1'}],'outputs':[output],'loss_kg':1,'output_kind':'FINISHED','require_finished_inspection':True,'note':'SYNTHETIC 11 = 10 finished + 1 loss'}
        assert p.post('/api/batches/transform',json=pack).status_code==409
        raw=input_result(p,raw);pack['inputs'][0]['expected_version']=raw['version']
        finished=post(p,'/api/batches/transform',pack)['lots'][0]
        assert public.get('/api/public/trace/'+finished['code']).status_code==403
        post(p,f"/api/packer/lots/{finished['id']}/submit-qa",{'expected_version':finished['version'],'note':'SYNTHETIC finished inspection'},expected=200)
        case=next(r for r in p.get('/api/qa/workspace').json()['requests'] if r['lot']['id']==finished['id'])
        issue_result(p,case)
        actual=next(l for l in p.get('/api/packer/workspace').json()['lots'] if l['id']==finished['id'])
        qr=post(p,f"/api/lots/{finished['id']}/qr",{'expected_version':actual['version']},expected=200)
        assert qr==post(p,f"/api/lots/{finished['id']}/qr",{'expected_version':actual['version']},expected=200)
        passport=public.get('/api/public/trace/'+qr['code']).json()
        assert passport['grading']['finished']=='Loại 2' and passport['grading']['sources'][0]['grade']=='Loại 1'
        assert passport['packingFacility']['name']==p.get('/api/auth/me').json()['user']['organization']
        # A completed season keeps its geometry, while public GIS still follows policy.
        admin.put('/api/admin/public-field-rules',json={'entity_type':'PLANTING_AREA','field_path':'boundary_geojson','is_public':True})
        revealed=public.get('/api/public/trace/'+qr['code']).json()
        admin.put('/api/admin/public-field-rules',json={'entity_type':'PLANTING_AREA','field_path':'boundary_geojson','is_public':False})
        assert revealed['growingAreas'][0]['boundaryGeojson']==area['boundaryGeojson']
        assert passport['growingSeasons'][0]['endDate']==str(today())
        water=next(a for a in passport['cultivationLogs'] if a['activity']=='IRRIGATION')
        fertilizer=next(a for a in passport['cultivationLogs'] if a['activity']=='FERTILIZER')
        assert water['data']['amount']==500 and water['data']['unit']=='lít'
        assert fertilizer['data']['product']=='SYNTHETIC organic fertilizer' and fertilizer['data']['amount']==20
        assert {root['id'],raw['id'],finished['id']}.issubset({n['id'] for n in passport['genealogy']['nodes']})
        assert {'HARVESTED','RECEIVED','PACKAGING','INPUT_QA_APPROVED','QA_APPROVED','QR_ISSUED'}.issubset({e['type'] for e in passport['timeline']})
        assert public.get('/api/public/trace/'+qr['code']+'/qr.svg').status_code==200
        assert admin.get(f"/api/lots/{finished['id']}/genealogy").status_code==200
        with SessionLocal() as db:
            assert db.get(HarvestLot,root['id']).season_id==s['id']
            assert db.query(QRCode).filter_by(lot_id=finished['id']).count()==1
            if crop.startswith('SYNTHETIC'):
                assert db.query(QRCode).filter_by(lot_id=finished['id']).one().product_id is None
                assert passport['name']==crop
