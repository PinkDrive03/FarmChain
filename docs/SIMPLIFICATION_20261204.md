# FarmChain — workflow simplification, 2026-12-04

## Audit before implementation

Scope: public traceability and the authenticated Farmer, Packer, QA, and Admin workspaces; their navigation, forms, API integrations, permissions, persistence, and existing regression tests. FR_TRACEABILITY.md documents requirements from earlier requests. ERD.md and RELATIONSHIPS.md describe the current relational schema. No independently numbered original FR/NFR or Use Case specification is present. Earlier requirements for 9 Packer, 8 QA and 11 Admin pages are superseded by the user's simplification request.

| Area | KEEP | MERGE | SIMPLIFY | REMOVE from normal workflow |
|---|---|---|---|---|
| Farmer | Province/polygon, season/activity/harvest/handover APIs, evidence and locking | Harvest lots + handovers; calendar/evidence/alerts in season | One activity entry, relevant next actions, focused overview | Separate alert and activity-log navigation; GIS 3D presentation |
| Packer | Confirmed receipt, partial/reject, stock guards, mass balance, N:M genealogy, QA submission | Raw stock into packing; QA tracking + finished stock + QR + dispatch into finished-lot management | Context actions by lot state; advanced adjustments disclosed on demand | Independent inventory/QR/QA/AI/log modules and staff chatbot |
| QA | Authorized acceptance, checklist/draft/decisions, immutable reports, certificates, containment | Requests + inspection; results/certificates/problems into quality records | Source/risk/verification inside dossier; advanced records in subviews | Independent genealogy/AI/recall/log navigation and staff chatbot |
| Admin | RBAC/org scope, GIS, end-to-end monitoring, incidents, audit, real chain retry/integrity, health | Users + organizations; quality into supply chain; technical tools into settings | Contextual lot evidence and fewer overview metrics | Independent technical dashboards and staff chatbot |
| Customer | Public DB lookup, real QR scanner, unified passport/all origins, recall/offline protection, grounded assistant | Feedback tracking into history/context menu | Three destinations, responsive web/PWA, optional account/settings | Fourth feedback navigation item; generic assistant outside a product |

No database tables, columns, migrations, API endpoints, business statuses, or audit records are removed. Backend guards and integration contracts are retained. Old URLs will resolve into consolidated destinations, preserving object/action parameters where meaningful. A local source backup was saved outside the repository before changes.

## Results

The sidebar now contains Farmer 4, Packer 4, QA 3, and Admin 5 destinations. Customer has 3 primary destinations (home, scan, history), with automatic desktop/mobile layout and optional view selection inside settings. Login and feedback tracking are secondary actions rather than additional primary tabs.

- Farmer: harvest and handover share one lot page. One activity modal switches its typed fields and uses the dedicated harvest API for harvest entries. Calendar, evidence and rule findings remain in season context.
- Packer: received material inventory is part of packing. Finished-lot management combines QA submission/status, provenance, conditional QR issuance/download/print and dispatch history. Successful packing opens the persisted finished output when there is one; no automatic QA approval is introduced. Rare stock corrections and source details expand on demand.
- QA: one inspection queue opens one dossier. Origin, cultivation, harvest and packing are one source view; results and risk analysis remain in the same dossier. Completed results, external certificates, containment/recall and feedback handling share quality records. Issued results are still immutable and corrections remain separate records.
- Admin: users and organizations share one page; quality incidents/recalls are within chain monitoring. Catalog, audit, Blockchain, AI and health are subviews of system administration. Genealogy, evidence and risk findings remain attached to lots. No specialist QA editing is added for Admin.
- Customer: one public passport still contains all origins, map, journey, QA results, certificates, integrity and recall. AI is available only for the currently opened product, with returned public references. Offline clears the passport rather than asserting a cached recall status. QR camera/image decoding and the service-worker no-store policy are retained.
- Shared settings: language and light/dark controls moved out of the sidebar into one header menu. No palette selector is added. Forms have explicit accessible labels, including select fields.
- Removed 16 unreferenced frontend components: old duplicate lot/QA/packing views, legacy workflow modals, account switcher, legacy public trace widgets, standalone staff assistant, 3D GIS view and overview decoration. Existing mascot originals, homepage comic, shared contact details and current QR scanner remain. The workspace footer is compact; the full public homepage footer is unchanged.

### Database and integrations

No schema, migration, table, column or production record is changed. The existing transformation API accepts an optional input grade so classification and packing commit atomically under the existing source locks. Validation failures roll back the grading/audit/outbox writes; clients that omit the new field retain their existing behavior. No endpoint or business status is added. Version checks, transactions, stock/mass guards, N:M genealogy, org scoping, public allowlists, append-only reports/audit and real Blockchain outbox/retry/verification are retained. Tests use newly created temporary SQLite databases; browser test mutations use a separate API on 127.0.0.1:8001 through a test Next server on :3001. No paid service is enabled.

### Verification

- Farmer/Packer regression: 8 passed.
- Packer/QA regression: 10 passed.
- QA/Admin/Customer regression: 10 passed.
- Complete backend suite after inline classification: 47 passed, including local signed Blockchain tests; two dependency deprecation warnings.
- Consolidated navigation: 155 checks passed; role-specific legacy URLs preserve entity/action parameters without adding permissions. Deep links also retain the selected object across login, with cross-role and external redirects rejected.
- Added atomic inline-grading regression: late-failure rollback, old-client behavior, successful packing, idempotent retry and stale stock reuse all passed.
- TypeScript and production build: passed (35 generated pages; old route aliases intentionally retained).
- VI/EN catalog: 1,901 checks passed across 52 TSX files; QR parser/service-worker: 11 checks passed.
- Final targeted visual check: Farmer dark KPI text uses the readable shared ink color; compact mobile footer measured 331 px.
- Headless Chrome workflow: all 16 staff destinations and Admin subviews passed at 390/1440px; shared EN/dark controls passed for all roles; legacy links and cross-role denial passed. The browser created a Farmer harvest, sent a handover, received it as Packer, graded/packed in one transaction, submitted to QA, accepted/issued a result, then verified the QR and anonymous Customer passport/grounded answer. Only the QA sample-draft fixture was entered through the actual API, explicitly synthetic. Customer invalid-code, offline clearing and automatic Web/Mobile layout passed with no page errors.
- Browser QR regression: 10 groups passed, including transparent SVG/PNG decode from database QR, video-frame camera decode, switching/stopping camera tracks, denied permission, public assistant, and no page errors. Camera input was simulated with canvas video frames; no physical phone/camera/printing claim.

### Limits

The existing Next.js installation reports a security advisory during development/build. Dependencies were not upgraded as part of the workflow refactor. External AI provider, hosted/testnet Blockchain deployment, physical phone camera and live hosting are not newly verified in this change. A missing provider remains unavailable rather than producing a fabricated result. Three-click completion is the target for routine actions after object selection; complex multi-output packing, evidence collection and full QA sample entry necessarily depend on the amount of data entered.


Browser artifacts and full source backup: `C:\Users\lenovo\.codex\backups\farmchain\simplify-20261204`. `workflow-results.json` records the consolidated UI run; `qr/results.json` records the camera/image regression.
