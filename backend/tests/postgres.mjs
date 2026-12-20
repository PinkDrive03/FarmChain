import { PGlite } from '../blockchain/node_modules/@electric-sql/pglite/dist/index.js';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';
import assert from 'node:assert/strict';
const backend=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const python=process.env.FARMCHAIN_TEST_PYTHON || path.join(backend,'.venv',process.platform==='win32'?'Scripts/python.exe':'bin/python');
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'farmchain-postgres-'));
const fixtures=path.join(dir,'fixtures.json');
execFileSync(python,[path.join(backend,'scripts/export_schema.py')],{cwd:backend,env:{...process.env,PYTHONUTF8:'1'},stdio:'pipe',windowsHide:true});
execFileSync(python,[path.join(backend,'tests/export_pg_fixtures.py'),fixtures],{cwd:backend,env:{...process.env,PYTHONUTF8:'1'},stdio:'pipe',windowsHide:true});
const pg=new PGlite();
let checks=0;
try {
  await pg.exec(fs.readFileSync(path.join(backend,'migrations/001_schema.sql'),'utf8'));
  for(const table of JSON.parse(fs.readFileSync(fixtures,'utf8'))) {
    for(const row of table.rows) {
      const names=Object.keys(row);
      const values=names.map(k=>table.jsonColumns.includes(k)&&row[k]!==null?JSON.stringify(row[k]):row[k]);
      await pg.query(`INSERT INTO "${table.table}" (${names.map(k=>`"${k}"`).join(',')}) VALUES (${names.map((_,i)=>'$'+(i+1)).join(',')})`,values);
    }
  }
  const security=fs.readFileSync(path.join(backend,'migrations/002_security.sql'),'utf8');
  await pg.exec(security);
  await pg.exec(security); // repeatable installation
  checks++;
  await pg.exec(`INSERT INTO organization(organization_id,name,org_type,status,created_at) VALUES('org-other','Synthetic second farm','FARMER_COOP','ACTIVE',now());
    INSERT INTO user_account(user_id,organization_id,role_id,full_name,email,password_hash,status,created_at) VALUES('farmer-other','org-other','role-farmer','Synthetic other','other@test.invalid','test-only','ACTIVE',now());
    INSERT INTO auth_session(token,user_id,expires_at,created_at) VALUES('session-other','farmer-other',now()+interval '1 hour',now()),('session-farmer','farmer-demo',now()+interval '1 hour',now()),('session-packer','packer-demo',now()+interval '1 hour',now()),('session-qa','qa-demo',now()+interval '1 hour',now()),('session-admin','admin-demo',now()+interval '1 hour',now());`);
  async function context(digest) {
    await pg.exec('RESET ROLE');
    await pg.query(`SELECT set_config('farmchain.session_digest',$1,false)`,[digest]);
    await pg.exec('SET ROLE farmchain_api');
  }
  await context('session-other');
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM harvest_lot WHERE lot_id='lot-xoai-004'`)).rows[0].n,0);checks++;
  assert.equal((await pg.query(`UPDATE harvest_lot SET status='APPROVED' WHERE lot_id='lot-xoai-004' RETURNING lot_id`)).rows.length,0);checks++;
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM audit_log`)).rows[0].n,0);checks++;
  await context('session-farmer');
  await pg.query(`INSERT INTO crop_type(crop_type_id,crop_name,variety,description) VALUES('manual-crop-test','Cây nhập tay PostgreSQL','Chưa khai báo','')`);checks++;
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM harvest_lot WHERE lot_id='lot-xoai-004'`)).rows[0].n,1);checks++;
  await pg.query(`INSERT INTO farming_task(task_id,season_id,created_by_user_id,activity_type,title,planned_at,status,created_at,updated_at) VALUES('calendar-rls','season-2026-mango','farmer-demo','IRRIGATION','Synthetic calendar task',now(),'PLANNED',now(),now())`);checks++;
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM farming_task WHERE task_id='calendar-rls'`)).rows[0].n,1);checks++;
  await context('session-other');
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM farming_task WHERE task_id='calendar-rls'`)).rows[0].n,0);checks++;
  assert.equal((await pg.query(`UPDATE farming_task SET status='DONE' WHERE task_id='calendar-rls' RETURNING task_id`)).rows.length,0);checks++;
  await context('session-farmer');
  await pg.query(`INSERT INTO lot_transformation(transformation_id,performed_by_user_id,transformation_type,performed_at,note) VALUES('farmer-allocation-rls','farmer-demo','FARMER_ALLOCATION',now(),'Synthetic permission check')`);checks++;
  await context('session-packer');
  assert.equal((await pg.query(`SELECT farmchain_private.has_role('QA') AS allowed`)).rows[0].allowed,true);checks++;
  await assert.rejects(pg.query(`INSERT INTO user_role_assignment(user_id,role_id,organization_id,status,created_at,updated_at) VALUES('packer-demo','role-admin','org-packer','ACTIVE',now(),now())`));checks++;
  await pg.exec("RESET ROLE; UPDATE user_account SET organization_id='org-other' WHERE user_id='packer-demo';");
  await context('session-packer');
  assert.equal((await pg.query(`SELECT farmchain_private.has_role('QA') AS allowed`)).rows[0].allowed,false);checks++;
  await pg.exec("RESET ROLE; UPDATE user_account SET organization_id='org-packer',role_id='role-customer' WHERE user_id='packer-demo';");
  await context('session-packer');
  assert.equal((await pg.query(`SELECT farmchain_private.has_role('QA') AS allowed`)).rows[0].allowed,false);checks++;
  await pg.exec("RESET ROLE; UPDATE user_account SET role_id='role-packer' WHERE user_id='packer-demo';");
  await context('session-packer');
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM harvest_lot WHERE lot_id='lot-xoai-003'`)).rows[0].n,1);checks++;
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM harvest_lot WHERE lot_id='lot-xoai-004'`)).rows[0].n,0);checks++;
  await context('session-qa');
  await pg.exec('RESET ROLE');
  await pg.exec(`INSERT INTO harvest_lot(lot_id,lot_code,area_id,season_id,created_by_user_id,uom_id,harvest_date,harvest_quantity,status,created_at,updated_at,custodian_org_id,kind,available_kg,record_version)
    SELECT 'wms-transfer-rls','WMS-TRANSFER-RLS',area_id,season_id,created_by_user_id,uom_id,harvest_date,5,'HANDOVER_PENDING',now(),now(),custodian_org_id,'TRANSFER',0,1 FROM harvest_lot WHERE lot_id='lot-xoai-004';
    INSERT INTO lot_handover(handover_id,lot_id,source_lot_id,quantity_kg,from_org_id,to_org_id,handed_by_user_id,handover_type,status,handed_over_at,note)
    VALUES('wms-handover-rls','wms-transfer-rls','lot-xoai-004',5,'org-farmer','org-packer','farmer-demo','FARMER_TO_PACKER','PENDING',now(),'Synthetic WMS request');`);
  await context('session-packer');
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM harvest_lot WHERE lot_id='lot-xoai-004'`)).rows[0].n,1);checks++;
  assert.equal((await pg.query(`UPDATE harvest_lot SET available_kg=1 WHERE lot_id='lot-xoai-004' RETURNING lot_id`)).rows.length,0);checks++;
  await pg.query(`UPDATE lot_handover SET status='ACCEPTED' WHERE handover_id='wms-handover-rls'`);checks++;
  assert.equal((await pg.query(`SELECT farmchain_private.role_code() AS code`)).rows[0].code,'PACKER');
  await pg.query(`INSERT INTO batch_edge(edge_id,transformation_id,parent_id,child_id,quantity_kg) VALUES('wms-edge-rls','farmer-allocation-rls','lot-xoai-004','wms-transfer-rls',5)`);checks++;
  await pg.query(`UPDATE harvest_lot SET custodian_org_id='org-packer',available_kg=5,status='RECEIVED' WHERE lot_id='wms-transfer-rls'`);checks++;
  await pg.exec('RESET ROLE');
  await pg.exec(`INSERT INTO planting_area(area_id,organization_id,crop_type_id,area_uom_id,area_name,area_size,status,created_at)
    VALUES('wms-other-area','org-other','crop-mango-cat-chu','uom-ha','Synthetic second origin',1,'ACTIVE',now());
    INSERT INTO crop_season(season_id,area_id,season_name,start_date,status) VALUES('wms-other-season','wms-other-area','Synthetic season','2026-01-01','ACTIVE');
    INSERT INTO harvest_lot(lot_id,lot_code,area_id,season_id,created_by_user_id,uom_id,harvest_date,harvest_quantity,status,created_at,updated_at,custodian_org_id,kind,available_kg,record_version)
    VALUES('wms-other-root','WMS-OTHER-ROOT','wms-other-area','wms-other-season','farmer-other','uom-kg','2026-12-01',5,'CULTIVATING',now(),now(),'org-other','HARVEST',0,1);
    INSERT INTO harvest_lot(lot_id,lot_code,area_id,season_id,created_by_user_id,uom_id,harvest_date,harvest_quantity,status,created_at,updated_at,custodian_org_id,qa_org_id,kind,available_kg,record_version)
    SELECT 'wms-finished','WMS-FINISHED',area_id,season_id,'packer-demo',uom_id,harvest_date,10,'QA_PENDING',now(),now(),'org-packer',(SELECT organization_id FROM user_account WHERE user_id='qa-demo'),'FINISHED',10,1 FROM harvest_lot WHERE lot_id='wms-transfer-rls';
    INSERT INTO batch_edge(edge_id,transformation_id,parent_id,child_id,quantity_kg) VALUES('wms-fg-a','farmer-allocation-rls','wms-transfer-rls','wms-finished',5),('wms-fg-b','farmer-allocation-rls','wms-other-root','wms-finished',5);`);
  await context('session-qa');
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM harvest_lot WHERE lot_id='wms-other-root'`)).rows[0].n,1);checks++;
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM planting_area WHERE area_id='wms-other-area'`)).rows[0].n,1);checks++;
  assert.equal((await pg.query(`UPDATE harvest_lot SET available_kg=1 WHERE lot_id='wms-other-root' RETURNING lot_id`)).rows.length,0);checks++;
  await pg.query(`INSERT INTO qa_inspection(inspection_id,lot_id,dossier_version_id,qa_org_id,assigned_to,status,record_version,submitted_at,updated_at)
    SELECT 'qa-case-rls','lot-xoai-002',v.dossier_version_id,(SELECT organization_id FROM user_account WHERE user_id='qa-demo'),'qa-demo','DRAFT',1,now(),now()
    FROM trace_dossier_version v JOIN trace_dossier d ON d.dossier_id=v.dossier_id WHERE d.lot_id='lot-xoai-002' ORDER BY v.version_no DESC LIMIT 1`); checks++;
  await pg.query(`INSERT INTO qa_inspection_report(report_id,lot_id,inspection_id,qa_org_id,decision,reason,snapshot_json,issued_by,issued_at)
    SELECT 'qa-report-rls','lot-xoai-002','qa-case-rls',organization_id,'SUPPLEMENT','Synthetic QA permission check','{"test":true}'::json,'qa-demo',now() FROM user_account WHERE user_id='qa-demo'`);checks++;
  assert.equal((await pg.query(`UPDATE qa_inspection_report SET reason='tampered' WHERE report_id='qa-report-rls' RETURNING report_id`)).rows.length,0);checks++;
  await context('session-other');
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM qa_inspection WHERE inspection_id='qa-case-rls'`)).rows[0].n,0);checks++;
  await context('session-packer');
  assert.equal((await pg.query(`UPDATE qa_inspection SET status='ISSUED' WHERE inspection_id='qa-case-rls' RETURNING inspection_id`)).rows.length,0);checks++;
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM qa_inspection_report WHERE report_id='qa-report-rls'`)).rows[0].n,1);checks++;
  await pg.exec('RESET ROLE');
  let qaImmutable=false;try{await pg.query(`UPDATE qa_inspection_report SET reason='tampered' WHERE report_id='qa-report-rls'`)}catch{qaImmutable=true}assert(qaImmutable);checks++;
  await context('session-qa');
  let cropDenied=false;
  try {await pg.query(`INSERT INTO crop_type(crop_type_id,crop_name,variety,description) VALUES('forbidden-crop-test','Unauthorized crop','unknown','')`)} catch {cropDenied=true}
  assert(cropDenied);checks++;
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM harvest_lot WHERE lot_id='lot-xoai-002'`)).rows[0].n,1);checks++;
  await context('');
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM harvest_lot WHERE lot_id='lot-xoai-001'`)).rows[0].n,1);checks++;
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM harvest_lot WHERE lot_id='lot-xoai-004'`)).rows[0].n,0);checks++;
  let denied=false;
  try {await pg.query(`INSERT INTO planting_area(area_id,organization_id,crop_type_id,area_uom_id,area_name,area_size,status,created_at) VALUES('bad','org-farmer','crop-mango-cat-chu','uom-ha','forbidden',1,'ACTIVE',now())`)} catch {denied=true}
  assert(denied);checks++;
  await context('session-admin');
  assert((await pg.query(`SELECT count(*)::int AS n FROM audit_log`)).rows[0].n>0);checks++;
  assert.equal((await pg.query(`UPDATE audit_log SET reason='tamper' RETURNING audit_id`)).rows.length,0);checks++;
  await pg.exec('RESET ROLE');
  let immutable=false;
  try {await pg.query(`UPDATE audit_log SET reason='tamper'`)} catch {immutable=true}
  assert(immutable);checks++;
  await pg.exec('RESET ROLE');
  await pg.exec(`INSERT INTO consumer_feedback(feedback_id,qr_id,feedback_type,description,status,created_at,tracking_digest,assigned_org_id,record_version)
    SELECT 'feedback-public-rls',qr_id,'TRACEABILITY','Synthetic feedback privacy test','RECEIVED',now(),repeat('a',64),(SELECT organization_id FROM user_account WHERE user_id='qa-demo'),1 FROM qr_code LIMIT 1`);
  await context('session-other');
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM consumer_feedback WHERE feedback_id='feedback-public-rls'`)).rows[0].n,0);checks++;
  await context('');
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM consumer_feedback WHERE feedback_id='feedback-public-rls'`)).rows[0].n,0);checks++;
  await pg.query("SELECT set_config('farmchain.feedback_digest',repeat('a',64),false)");
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM consumer_feedback WHERE feedback_id='feedback-public-rls'`)).rows[0].n,1);checks++;
  assert.equal((await pg.query(`UPDATE consumer_feedback SET status='CLOSED' WHERE feedback_id='feedback-public-rls' RETURNING feedback_id`)).rows.length,0);checks++;
  await pg.query("SELECT set_config('farmchain.feedback_digest','',false)");
  await context('session-qa');
  assert.equal((await pg.query(`SELECT count(*)::int AS n FROM consumer_feedback WHERE feedback_id='feedback-public-rls'`)).rows[0].n,1);checks++;
  await pg.exec('RESET ROLE');
  const tables=(await pg.query(`SELECT count(*)::int AS n FROM pg_tables WHERE schemaname='public'`)).rows[0].n;
  console.log(JSON.stringify({engine:'PostgreSQL via PGlite WASM',tables,checks,status:'passed'}));
} finally {await pg.close();const absolute=path.resolve(dir);assert(absolute.startsWith(path.resolve(os.tmpdir())+path.sep)&&path.basename(absolute).startsWith('farmchain-postgres-'));fs.rmSync(absolute,{recursive:true,force:true});}
