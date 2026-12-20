from sqlalchemy import create_engine,inspect
from app.qr_schema import migrate_optional_qr_product


def test_legacy_sqlite_qr_rows_foreign_keys_indexes_and_triggers_are_preserved():
    engine=create_engine('sqlite://')
    with engine.begin() as c:
        c.exec_driver_sql('PRAGMA foreign_keys=ON')
        c.exec_driver_sql('CREATE TABLE gs1_product(product_id TEXT PRIMARY KEY)')
        c.exec_driver_sql('CREATE TABLE qr_code(qr_id TEXT PRIMARY KEY,product_id VARCHAR(64) NOT NULL REFERENCES gs1_product(product_id), canonical_uri TEXT UNIQUE)')
        c.exec_driver_sql('CREATE TABLE feedback(id TEXT PRIMARY KEY,qr_id TEXT REFERENCES qr_code(qr_id))')
        c.exec_driver_sql('CREATE TABLE qr_audit(id TEXT)')
        c.exec_driver_sql('CREATE INDEX qr_product_idx ON qr_code(product_id)')
        c.exec_driver_sql('CREATE TRIGGER qr_insert_audit AFTER INSERT ON qr_code BEGIN INSERT INTO qr_audit VALUES(NEW.qr_id); END')
        c.exec_driver_sql("INSERT INTO gs1_product VALUES('p');")
        c.exec_driver_sql("INSERT INTO qr_code VALUES('old','p','https://farmchain/trace/old')")
        c.exec_driver_sql("INSERT INTO feedback VALUES('f','old')")
    migrate_optional_qr_product(engine);migrate_optional_qr_product(engine)
    assert next(c for c in inspect(engine).get_columns('qr_code') if c['name']=='product_id')['nullable']
    with engine.begin() as c:
        assert c.exec_driver_sql('SELECT * FROM qr_code').one()==('old','p','https://farmchain/trace/old')
        assert c.exec_driver_sql('SELECT qr_id FROM feedback').scalar()=='old'
        c.exec_driver_sql("INSERT INTO qr_code VALUES('new',NULL,'https://farmchain/trace/new')")
        assert c.exec_driver_sql('SELECT count(*) FROM qr_audit').scalar()==2
        assert not c.exec_driver_sql('PRAGMA foreign_key_check').all()
        assert c.exec_driver_sql('PRAGMA foreign_keys').scalar()==1
        assert 'qr_product_idx' in {x['name'] for x in inspect(c).get_indexes('qr_code')}
