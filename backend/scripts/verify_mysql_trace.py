"""Run real API workflow tests in a new private MySQL database, preserving the operational DB."""
import argparse,json,os,subprocess,sys
from pathlib import Path
from uuid import uuid4
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.settings import settings
from sqlalchemy import create_engine,inspect,MetaData,select,func
from sqlalchemy.engine import make_url

parser=argparse.ArgumentParser();parser.add_argument('--focused',action='store_true');parser.add_argument('--evidence',action='store_true');parser.add_argument('--finished-qr',action='store_true');args=parser.parse_args()
source=make_url(settings.migration_database_url or settings.database_url)
if not source.drivername.startswith('mysql') or source.database!='farmchain':
    raise SystemExit('Run only against the configured local farmchain MySQL server.')
name='farmchain_test_trace_'+datetime.now(timezone.utc).strftime('%Y%m%d')+'_'+uuid4().hex[:8]
server=create_engine(source.set(database=None),pool_pre_ping=True)
with server.begin() as c:
    c.exec_driver_sql('CREATE DATABASE `'+name+'` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci')
server.dispose()
url=source.set(database=name).render_as_string(hide_password=False)
output=Path(os.environ['LOCALAPPDATA'])/'FarmChain/trace-flow';output.mkdir(parents=True,exist_ok=True)
# Private runtime configuration is outside source control and never printed.
(output/'runtime.json').write_text(json.dumps({'databaseUrl':url,'database':name}),encoding='utf-8')
env={**os.environ,'PYTHONIOENCODING':'utf-8','FARMCHAIN_TEST_DATABASE_URL':url,'FARMCHAIN_PUBLIC_BASE_URL':'http://localhost:3001'}
backend=Path(__file__).resolve().parents[1]
# Exercise upgrading an existing NOT NULL QR product reference on the same MySQL
# engine, before fixtures are inserted. The operational database is never changed.
from app.database import Base
legacy=create_engine(source.set(database=name))
Base.metadata.create_all(legacy)
with legacy.begin() as c:c.exec_driver_sql('ALTER TABLE qr_code MODIFY COLUMN product_id VARCHAR(64) NOT NULL')
legacy.dispose()
files=['tests/test_harvest_passport_flow.py'] if args.focused else ['tests/test_harvest_passport_flow.py','tests/test_facility_integration.py','tests/test_farmer_workflow.py','tests/test_customer_experience.py']
if args.evidence:files=['tests/test_evidence_flow.py','tests/test_harvest_passport_flow.py']
if args.finished_qr:files=['tests/test_finished_qr_gate.py']
result=subprocess.run([sys.executable,'-m','pytest',*files,'-q','--tb=short','--disable-warnings'],cwd=backend,env=env)
target=create_engine(source.set(database=name));meta=MetaData();meta.reflect(bind=target)
with target.connect() as c:
    counts={n:c.scalar(select(func.count()).select_from(meta.tables[n])) for n in ['planting_area','crop_season','cultivation_activity','harvest_lot','lot_handover','lot_receipt','batch_edge','qa_inspection_report','qr_code']}
summary={'status':'passed' if result.returncode==0 else 'failed','engine':'mysql','testDatabase':name,'operationalDatabase':'farmchain','operationalBusinessWrites':False,'legacyQrMigration':True,'photoEvidence':args.evidence,'finishedQrGate':args.finished_qr,'persistedCounts':counts}
(output/'mysql-result.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps(summary),flush=True)
target.dispose();sys.exit(result.returncode)
