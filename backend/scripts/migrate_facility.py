"""Back up and apply the additive facility migration to an explicitly named database."""
import argparse
import json
import sys
from pathlib import Path
from uuid import uuid4

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import create_engine,inspect,MetaData,select,func
from sqlalchemy.orm import Session
from app.database import engine,migrate_database,utcnow
from app.settings import settings
from app.operations import backup

parser=argparse.ArgumentParser()
parser.add_argument('--confirm-database',required=True)
parser.add_argument('--backup-dir',required=True,type=Path)
parser.add_argument('--enable-demo',action='store_true')
args=parser.parse_args()
target=create_engine(settings.migration_database_url,pool_pre_ping=True) if settings.migration_database_url else engine
if target.dialect.name!='mysql' or target.url.database!=args.confirm_database:
    raise SystemExit('Refusing migration: the MySQL database name must match --confirm-database.')
if args.backup_dir.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
    raise SystemExit('Choose a private backup directory outside the repository.')
args.backup_dir.mkdir(parents=True,exist_ok=True)
stamp=utcnow().strftime('%Y%m%dT%H%M%SZ')+'-'+uuid4().hex[:8]
backup_path=backup(target,args.backup_dir/('facility-before-'+stamp+'.json'))
actual=MetaData();actual.reflect(bind=target)
# Sessions and caches can expire concurrently. Business rows must never decrease.
volatile={'auth_session','password_reset_token','ai_response_cache','api_rate_limit','idempotency_request','schema_migration'}
with target.connect() as c:
    before={t.name:c.scalar(select(func.count()).select_from(t)) for t in actual.sorted_tables if t.name not in volatile}
migrate_database(target)
with target.connect() as c:
    after={name:c.scalar(select(func.count()).select_from(actual.tables[name])) for name in before}
    reduced=[name for name in before if after[name]<before[name]]
    if reduced:raise RuntimeError('Row-count verification failed for '+', '.join(reduced)+'; backup is preserved.')
columns=inspect(target)
assert 'user_role_assignment' in columns.get_table_names()
assert all('stage' in {c['name'] for c in columns.get_columns(t)} for t in ['qa_inspection','qa_inspection_report'])
assert next(c for c in columns.get_columns('qr_code') if c['name']=='product_id')['nullable']
if args.enable_demo:
    from app.facility import enable_demo_facility
    with Session(target) as db:
        enable_demo_facility(db);db.commit()
result={'status':'passed','engine':target.dialect.name,'database':target.url.database,
    'migration':'005_batch_qr','tables':len(columns.get_table_names()),
    'existingTablesChecked':len(before),'existingRowsBefore':sum(before.values()),
    'existingRowsAfterMigration':sum(after.values()),'reducedTables':reduced,
    'demoFacilityEnabled':args.enable_demo,'backup':str(backup_path)}
summary=args.backup_dir/('facility-result-'+stamp+'.json')
summary.write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result))
