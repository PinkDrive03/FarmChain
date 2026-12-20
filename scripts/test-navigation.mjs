import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
import ts from 'typescript';

const exports = {};
vm.runInNewContext(ts.transpileModule(fs.readFileSync('lib/rbac.ts', 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText, { exports, URLSearchParams, URL });

const { navigationForRole, canViewPage, consolidatedHref, dashboardPages, dashboardDestination } = exports;
let checks = 0;
for (const [role, count] of Object.entries({ FARMER: 4, PACKER: 5, QA: 5, ADMIN: 5, CUSTOMER: 0 })) {
  const pages = navigationForRole(role);
  assert.equal(pages.length, count);
  assert.equal(new Set(pages.map(p => p.page)).size, count);
  for (const page of Object.keys(dashboardPages)) {
    const destination = dashboardDestination(role, page).page;
    // A legacy route can only resolve to an already-authorized destination.
    assert.equal(canViewPage(role, page), pages.some(p => p.page === destination));
    checks++;
  }
}
for (const [role, page, target, query] of [
  ['FARMER', 'ban-giao', 'lo-nong-san', 'lot=lot-1&action=handover'],
  ['PACKER', 'qr-xuat-kho', 'kho-thanh-pham', 'lot=lot-2&action=dispatch'],
  ['QA', 'canh-bao-ai', 'kiem-duyet', 'lot=lot-3'],
  ['QA', 'cach-ly-thu-hoi', 'kiem-duyet', 'lot=lot-4&action=contain'],
  ['ADMIN', 'blockchain-explorer', 'cai-dat', 'metric=chain'],
  ['ADMIN', 'chat-luong-thu-hoi', 'giam-sat-chuoi', 'lot=lot-5'],
]) {
  const url = new URL(consolidatedHref(role, page, query), 'https://farmchain.test');
  assert.equal(url.pathname, `/dashboard/${target}`);
  for (const [key, value] of new URLSearchParams(query)) assert.equal(url.searchParams.get(key), value);
  checks++;
}
assert.equal(new URL(consolidatedHref('QA', 'canh-bao-ai', 'tab=5'), 'https://farmchain.test').searchParams.get('tab'), '5');
assert(!canViewPage('PACKER', 'tai-khoan'));
assert(!canViewPage('FARMER', 'kiem-duyet'));
assert(canViewPage('QA', 'dong-goi')); // Shared navigation; server grants still gate commands.
assert.equal(exports.dashboardNext('FARMER', '/dashboard/ban-giao?lot=harvest-1&action=handover'), '/dashboard/lo-nong-san?lot=harvest-1&action=handover');
assert.equal(exports.dashboardNext('PACKER', '/dashboard/tai-khoan'), '/dashboard/tong-quan');
assert.equal(exports.dashboardNext('QA', '//external.example/dashboard/kiem-duyet'), '/dashboard/tong-quan');
assert.equal(exports.dashboardNext('ADMIN', '/dashboard/../../external'), '/dashboard/tong-quan');
assert.equal(exports.dashboardNext('FARMER', null), '/dashboard/tong-quan');
console.log(`Consolidated navigation: ${checks + 9} checks passed.`);
