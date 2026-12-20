"""Finished packing inherits issued input approval and publishes a QR."""
from app.database import SessionLocal
from app.models import QRCode,QAInspectionReport, GS1Config, GS1Product
from test_upgrade import client_for
from test_farmer_workflow import post
from test_packer_workflow import source,packaging



def test_finished_packing_releases_qr_after_input_approval():
    with client_for('FARMER') as farmer,client_for('PACKER') as facility,client_for() as customer:
        _,raw=source(farmer,facility,10)
        before=next(l for l in facility.get('/api/packer/workspace').json()['lots'] if l['id']==raw['id'])
        assert before['inputQuality']['status']=='APPROVED' and not before['commercialEligible']
        finished=post(facility,'/api/batches/transform',{'inputs':[{'lot_id':raw['id'],'quantity_kg':10,'expected_version':raw['version'],'grade':'Loại 1'}],'outputs':[packaging(9)],'loss_kg':1,'output_kind':'FINISHED','note':'SYNTHETIC finished QR release'})['lots'][0]
        approved=next(l for l in facility.get('/api/packer/workspace').json()['lots'] if l['id']==finished['id'])
        assert approved['status']=='APPROVED' and approved['commercialEligible'] and approved['qr']
        qr=post(facility,f"/api/lots/{approved['id']}/qr",{'expected_version':approved['version']},expected=200)
        assert qr['code']==approved['code']
        passport=customer.get('/api/public/trace/'+qr['code'])
        assert passport.status_code==200,passport.text
        assert passport.json()['qa']['decision']=='INPUT_APPROVAL_INHERITED'
        assert customer.get('/api/public/trace/'+qr['code']+'/qr.svg').status_code==200
        with SessionLocal() as db:
            assert db.query(QRCode).filter_by(lot_id=approved['id']).count()==1
            assert db.query(QAInspectionReport).filter_by(lot_id=approved['id']).count()==0

def test_missing_gs1_catalog_still_issues_real_qr(tmp_path, monkeypatch):
    """A fresh operational installation may have no GS1 catalog/configuration."""
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import sessionmaker
    from app.database import Base, get_db
    from app.main import app
    from app.seed import seed_database
    from app.models import ConsumerFeedback
    import test_finished_qr_gate as gate

    engine = create_engine('sqlite:///' + (tmp_path / 'empty-qr-catalog.db').as_posix(), connect_args={'check_same_thread': False})
    event.listen(engine, 'connect', lambda connection, _: connection.execute('PRAGMA foreign_keys=ON'))
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as db:
        seed_database(db)
        db.query(ConsumerFeedback).delete()
        db.execute(Base.metadata.tables['lot_alert_subscription'].delete())
        db.query(QRCode).delete(); db.query(GS1Product).delete(); db.query(GS1Config).delete(); db.commit()
    def isolated_db():
        with factory() as db:
            yield db
    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = isolated_db
    monkeypatch.setattr(gate, 'SessionLocal', factory)
    try:
        gate.test_finished_packing_releases_qr_after_input_approval()
        with factory() as db:
            assert db.query(GS1Config).count() == 1
            assert db.query(GS1Product).count() == 0
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous
        engine.dispose()
