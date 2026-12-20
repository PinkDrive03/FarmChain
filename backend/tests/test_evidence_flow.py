"""Real persisted photo uploads, genealogy/public privacy, and binary integrity."""
import asyncio
import hashlib
import io
import pytest
from dataclasses import replace
from app import api_files as files_api
from PIL import Image
from sqlalchemy import select, func
from app.database import SessionLocal
from app.models import FileAsset, FileAssetContent, CultivationActivityAttachment
from app.api_files import persist_file
from app.settings import settings
from test_upgrade import client_for
from test_harvest_passport_flow import growing, harvest
from test_farmer_workflow import post
from test_packer_workflow import packaging
from facility_helpers import input_result, issue_result


def photo(color="green"):
    output=io.BytesIO();Image.new("RGB",(20,20),color).save(output,format="PNG")
    return output.getvalue()


def attach(client,path,color="green",public=True,lot=False):
    body={"is_public":str(public).lower()}
    if lot:body["document_type"]="HARVEST_EVIDENCE"
    result=client.post(path,data=body,files={"file":("evidence.png",photo(color),"image/png")})
    assert result.status_code==201,result.text
    return result.json()["id"]


def test_cultivation_and_harvest_photos_follow_chain_to_public_customer(monkeypatch):
    monkeypatch.setattr(files_api,"settings",replace(settings,file_storage="database"))
    with client_for("FARMER") as farmer,client_for("PACKER") as packer,client_for() as customer:
        area,season,_=growing(farmer)
        activities=[a for a in farmer.get('/api/farmer/workspace').json()['activities'] if a['seasonId']==season['id']]
        public_files={}
        for activity in activities:
            public_files[activity['id']]=attach(farmer,f"/api/farmer/activities/{activity['id']}/files")
        private=attach(farmer,f"/api/farmer/activities/{activities[0]['id']}/files","red",False)
        root=harvest(farmer,season)
        harvest_file=attach(farmer,f"/api/lots/{root['id']}/files","blue",lot=True)
        # An explicitly public photo from an unrelated farm/season must not leak.
        _,other,_=growing(farmer)
        unrelated=attach(farmer,f"/api/lots/{harvest(farmer,other)['id']}/files","yellow",lot=True)
        child=post(farmer,f"/api/farmer/lots/{root['id']}/handovers",{'expected_version':root['version'],'target_org_id':'org-packer','quantity_kg':12})['lot']
        pending=packer.get(f"/api/lots/{child['id']}/workflow-details")
        assert pending.status_code==200
        assert set(public_files).issubset({a['id'] for a in pending.json()['activities']})
        assert {private,*public_files.values()}.issubset({file['id'] for a in pending.json()['activities'] for file in a['files']})
        raw=post(packer,f"/api/lots/{child['id']}/receive",{'expected_version':child['version'],'received_kg':12,'difference_disposition':'UNEXPLAINED','reason':'Synthetic photo workflow'},expected=200)['lot']
        raw=input_result(packer,raw)
        finished=post(packer,'/api/batches/transform',{'inputs':[{'lot_id':raw['id'],'quantity_kg':12,'expected_version':raw['version'],'grade':'Loại 1'}],'outputs':[packaging(11)],'loss_kg':1,'output_kind':'FINISHED','require_finished_inspection':True,'note':'Synthetic photo workflow'})['lots'][0]
        dossier=packer.get(f"/api/lots/{finished['id']}/workflow-details")
        assert dossier.status_code==200
        for activity in dossier.json()['activities']:
            for file in activity['files']:assert packer.get(file['url']).status_code==200
        assert packer.get(f"/api/lots/{finished['id']}/files/{unrelated}").status_code==404
        assert customer.get(f"/api/lots/{finished['id']}/files/{private}").status_code==401
        assert customer.get('/api/public/trace/'+finished['code']).status_code==403
        post(packer,f"/api/packer/lots/{finished['id']}/submit-qa",{'expected_version':finished['version'],'note':'Synthetic photo evidence check'},expected=200)
        case=next(r for r in packer.get('/api/qa/workspace').json()['requests'] if r['lot']['id']==finished['id'])
        issue_result(packer,case)
        actual=next(l for l in packer.get('/api/packer/workspace').json()['lots'] if l['id']==finished['id'])
        qr=post(packer,f"/api/lots/{finished['id']}/qr",{'expected_version':actual['version']},expected=200)
        trace=customer.get('/api/public/trace/'+qr['code']).json()
        assert {file['id'] for file in trace['documents']}=={harvest_file}
        for activity in trace['cultivationLogs']:
            expected={public_files[activity['id']]} if activity['id'] in public_files else set()
            assert {file['id'] for file in activity['files']}==expected
            for file in activity['files']:assert customer.get(file['url']).content==photo()
        for file_id in [private,unrelated]:
            assert customer.get(f"/api/public/trace/{qr['code']}/files/{file_id}").status_code==404
        result=customer.get(f"/api/public/trace/{qr['code']}/files/{harvest_file}")
        assert result.content==photo('blue') and result.headers['content-disposition'].startswith('inline')
        assert result.headers['cache-control']=='no-store'
        # Retrieve from a fresh DB session, independent of filesystem/server memory.
        with SessionLocal() as db:
            asset=db.get(FileAsset,harvest_file);content=bytes(db.get(FileAssetContent,harvest_file).content)
            assert asset.storage_url=='database:'+harvest_file
            assert content==photo('blue') and asset.checksum==hashlib.sha256(content).hexdigest()


def test_blob_and_metadata_rollback_together_in_production(monkeypatch):
    monkeypatch.setattr(files_api,"settings",replace(settings,file_storage="database"))
    monkeypatch.setattr(files_api,"settings",replace(settings,file_storage="database",environment="production"))
    from app.models import UserAccount
    with SessionLocal() as db:
        user=db.query(UserAccount).filter_by(email='nongho@farmchain.demo').one()
        asyncio.run(persist_file(db,user,'file-rollback-evidence',photo(),'image/png','test.png'))
        db.flush()
        assert db.get(FileAssetContent,'file-rollback-evidence')
        db.rollback()
    with SessionLocal() as db:
        assert db.get(FileAsset,'file-rollback-evidence') is None
        assert db.get(FileAssetContent,'file-rollback-evidence') is None


def test_phone_metadata_removed_and_invalid_file_not_saved(monkeypatch):
    monkeypatch.setattr(files_api,"settings",replace(settings,file_storage="database"))
    with client_for('FARMER') as farmer,client_for('PACKER') as packer:
        _,s,_=growing(farmer)
        activity=next(a for a in farmer.get('/api/farmer/workspace').json()['activities'] if a['seasonId']==s['id'])
        path=f"/api/farmer/activities/{activity['id']}/files"
        output=io.BytesIO();exif=Image.Exif();exif[270]='private phone metadata'
        Image.new('RGB',(12,12),'red').save(output,format='JPEG',exif=exif)
        r=farmer.post(path,data={'is_public':'true'},files={'file':('phone.jpg',output.getvalue(),'image/jpeg')})
        assert r.status_code==201,r.text
        file_id=r.json()['id']
        loaded=farmer.get(path+'/'+file_id)
        assert loaded.status_code==200
        assert not Image.open(io.BytesIO(loaded.content)).getexif()
        assert packer.post(path,files={'file':('photo.png',photo(),'image/png')}).status_code==403
        with SessionLocal() as db:before=db.scalar(select(func.count()).select_from(FileAssetContent))
        invalid=farmer.post(path,files={'file':('photo.png',b'not an image','image/png')})
        assert invalid.status_code==422
        with SessionLocal() as db:assert db.scalar(select(func.count()).select_from(FileAssetContent))==before
