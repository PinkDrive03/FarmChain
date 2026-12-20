"""Relax the optional GS1 catalog link without deleting QR records or their references."""
import re
from sqlalchemy import inspect


def migrate_optional_qr_product(engine):
    columns=inspect(engine).get_columns('qr_code')
    if next(c for c in columns if c['name']=='product_id')['nullable']:
        return
    if engine.dialect.name=='mysql':
        with engine.begin() as c:
            c.exec_driver_sql('ALTER TABLE qr_code MODIFY COLUMN product_id VARCHAR(64) NULL')
    elif engine.dialect.name=='postgresql':
        with engine.begin() as c:
            c.exec_driver_sql('ALTER TABLE qr_code ALTER COLUMN product_id DROP NOT NULL')
    elif engine.dialect.name=='sqlite':
        # SQLite has no ALTER COLUMN. Preserve the exact existing table, indexes,
        # triggers and incoming foreign keys in one explicit transaction.
        with engine.connect() as c:
            ddl=c.exec_driver_sql("SELECT sql FROM sqlite_master WHERE type='table' AND name='qr_code'").scalar_one()
            artifacts=c.exec_driver_sql("SELECT sql FROM sqlite_master WHERE tbl_name='qr_code' AND type IN ('index','trigger') AND sql IS NOT NULL").scalars().all()
            changed,n=re.subn(r'(\bproduct_id\b\s+[^,\n]+?)\s+NOT NULL',r'\1',ddl,count=1,flags=re.I)
            if n!=1:raise RuntimeError('Unrecognized legacy QR schema; no records changed.')
            changed=re.sub(r'^CREATE TABLE\s+(?:"qr_code"|qr_code)', 'CREATE TABLE qr_code_optional_product',changed,count=1,flags=re.I)
            names=','.join('"'+col['name']+'"' for col in columns)
            c.commit();c.exec_driver_sql('PRAGMA foreign_keys=OFF');c.commit()
            try:
                c.exec_driver_sql('BEGIN IMMEDIATE')
                c.exec_driver_sql(changed)
                c.exec_driver_sql(f'INSERT INTO qr_code_optional_product ({names}) SELECT {names} FROM qr_code')
                c.exec_driver_sql('DROP TABLE qr_code')
                c.exec_driver_sql('ALTER TABLE qr_code_optional_product RENAME TO qr_code')
                for sql in artifacts:c.exec_driver_sql(sql)
                if c.exec_driver_sql('PRAGMA foreign_key_check').all():
                    raise RuntimeError('Foreign key verification failed; QR migration rolled back.')
                c.commit()
            except BaseException:
                c.rollback();raise
            finally:
                c.exec_driver_sql('PRAGMA foreign_keys=ON');c.commit()
    else:
        raise RuntimeError('Unsupported database for optional QR catalog link.')
