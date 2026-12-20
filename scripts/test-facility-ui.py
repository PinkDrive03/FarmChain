"""Real browser flow on an explicitly isolated SQLite API; never writes to hosted/MySQL data."""
import argparse,base64,json,re,uuid
from datetime import date,timedelta
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright,expect

parser=argparse.ArgumentParser();parser.add_argument('--url',default='http://localhost:3001');parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args();base=args.url.rstrip('/');args.output.mkdir(parents=True,exist_ok=True)
assert urlparse(base).hostname in {'localhost','127.0.0.1'}
errors=[];checks=[]
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',headless=True)
    context=browser.new_context(viewport={'width':1440,'height':1000},reduced_motion='reduce')
    health=context.request.get(base+'/backend/api/health').json()
    assert health['database']=='sqlite' or (health['database']=='mysql' and health.get('testDatabase','').startswith('farmchain_test_trace_')),'Refusing business writes outside an isolated test database'
    accounts=context.request.get(base+'/backend/api/demo/accounts').json()['accounts']
    factory=next(a for a in accounts if a['role']=='PACKER');farmer=next(a for a in accounts if a['role']=='FARMER')
    key='farmchain:onboarding:v1:'+factory['id']+':PACKER'
    context.add_init_script('localStorage.setItem('+json.dumps(key+':skip')+',"1")')
    page=context.new_page();page.set_default_navigation_timeout(120000);expect.set_options(timeout=60000)
    page.on('pageerror',lambda e:errors.append(str(e)))
    def request(client,path,body=None,method='POST',status=200):
        r=client.fetch(base+'/backend'+path,method=method,data=body,headers={'Idempotency-Key':str(uuid.uuid4())})
        assert r.status==status,(path,r.status,r.text());return r.json()
    f=browser.new_context()
    request(f.request,'/api/auth/login',{'email':farmer['email'],'password':farmer['demoPassword']})
    f.add_init_script('localStorage.setItem('+json.dumps('farmchain:onboarding:v1:'+farmer['id']+':FARMER:skip')+',"1")')
    area=request(f.request,'/api/farmer/areas',{'name':'SYNTHETIC UI orchard '+uuid.uuid4().hex[:8],'crop_name':'Xoài Cát Chu','boundary_geojson':{'type':'Polygon','coordinates':[[[105,10],[105.001,10],[105.001,10.001],[105,10.001],[105,10]]]}},status=201)['area']
    season=request(f.request,'/api/farmer/seasons',{'area_id':area['id'],'name':'SYNTHETIC UI complete season','start_date':str(date.today()-timedelta(days=10)),'actual_area_ha':1},status=201)['season']
    for kind,data in [('SOWING',{'method':'SYNTHETIC planting','area_ha':1}),('IRRIGATION',{'amount':500,'unit':'lít','method':'SYNTHETIC drip','area_ha':1}),('FERTILIZER',{'product':'SYNTHETIC organic fertilizer','amount':20,'unit':'kg','method':'SYNTHETIC base application','area_ha':1})]:
        when=str(date.today()-timedelta(days=2))
        request(f.request,'/api/farmer/cultivation-logs',{'area_id':area['id'],'season_id':season['id'],'activity_type':kind,'activity_detail':'SYNTHETIC field record','log_date':when,'occurred_at':when+'T08:00:00+07:00','activity_data':data},status=201)
    page.goto(base+'/dang-nhap',wait_until='domcontentloaded')
    expect(page.locator('.auth-roles button')).to_have_count(4)
    expect(page.locator('.auth-roles button').last).to_be_enabled()
    page.locator('.auth-roles button').filter(has_text=factory['roleLabel']).click();page.locator('#credentials button[type=submit]').click()
    page.wait_for_url('**/dashboard/tong-quan')
    expect(page.locator('#workspace-menu nav a')).to_have_count(5)
    expect(page.locator('.guided-tour')).to_have_count(0)
    checks.append('Four login choices and one five-tab facility dashboard; permanent skip honored')

    page.goto(base+'/dashboard/tiep-nhan-dong-goi',wait_until='domcontentloaded')
    field=f.new_page();field.set_default_navigation_timeout(120000)
    field.goto(base+'/dashboard/tong-quan',wait_until='domcontentloaded')
    field.get_by_label('Chọn mùa vụ',exact=True).select_option(season['id'])
    field.locator('[data-tour="farmer-harvest"]').click()
    harvesting=field.locator('[data-tour="farmer-harvest-form"]')
    expect(harvesting.locator('[name="complete_season"]')).to_have_value('yes')
    harvesting.locator('[name="quantity"]').fill('12')
    harvesting.locator('[name="initial_quality"]').fill('Loại 1')
    with field.expect_response(lambda r:'/harvests' in r.url and r.request.method=='POST') as h:
        harvesting.get_by_role('button',name='Xác nhận thu hoạch & tạo lô',exact=True).click()
    assert h.value.status==201,h.value.text();root=h.value.json()['lot']
    field.wait_for_url('**/dashboard/lo-nong-san?lot='+root['id'])
    field.get_by_role('link',name='Tạo bàn giao',exact=True).click()
    handover=field.locator('[data-tour="farmer-handover-form"]')
    handover.locator('[name="target_org_id"]').select_option('org-packer')
    handover.locator('[name="quantity_kg"]').fill('12')
    with field.expect_response(lambda r:'/handovers' in r.url and r.request.method=='POST') as handed:
        handover.get_by_role('button',name='Gửi yêu cầu bàn giao',exact=True).click()
    assert handed.value.status==201,handed.value.text();raw=handed.value.json()['lot']
    expect(page.get_by_text(raw['code'],exact=True).first).to_be_visible(timeout=20000)
    field.goto(base+'/dashboard/vung-trong',wait_until='domcontentloaded')
    expect(field.get_by_label('Hiển thị vùng',exact=True)).to_have_value('growing')
    expect(field.locator('.growing-area-details option').filter(has_text=area['name'])).to_have_count(0)
    field.get_by_label('Hiển thị vùng',exact=True).select_option('all')
    expect(field.locator('.growing-area-details option').filter(has_text=area['name'])).to_have_count(1)
    checks.append('Farmer harvest button creates 12 kg, closes season, preserves historic polygon, and the receiving dashboard updates without a reload')

    page.goto(base+f"/dashboard/tiep-nhan-dong-goi?lot={raw['id']}",wait_until='domcontentloaded')
    page.locator('.workflow-object-toolbar').get_by_role('link',name='Tiếp nhận',exact=True).click()
    receive=page.locator('[data-tour="packer-receive-form"]')
    receive.get_by_label('Khối lượng thực nhận (kg) *',exact=True).fill('11')
    receive.locator('[name="location"]').fill('SYNTHETIC / Receiving')
    receive.locator('[name="reason"]').fill('SYNTHETIC scale discrepancy for UI regression only')
    receive.get_by_role('button',name='Xác nhận',exact=True).click();expect(receive).to_have_count(0)
    def lot(lot_id):return next(l for l in context.request.get(base+'/backend/api/packer/workspace').json()['lots'] if l['id']==lot_id)
    raw=lot(raw['id']);assert raw['availableKg']==11 and raw['inputQuality']['status']=='PENDING'
    assert raw['qr'] is None
    checks.append('Farmer handover received with real weight/discrepancy; incoming QA request created automatically')

    def inspect(lot_id,stage):
        page.goto(base+f'/dashboard/kiem-duyet?stage={stage}&lot={lot_id}&tab=5',wait_until='domcontentloaded')
        page.locator('[data-tour="qa-results"]').get_by_role('link').filter(has_text='Tiếp nhận yêu cầu').click()
        accept=page.locator('[data-tour="qa-accept-form"]')
        accept.locator('[name="reason"]').fill('SYNTHETIC browser inspection assignment')
        accept.get_by_role('button',name='Xác nhận',exact=True).click();expect(accept).to_have_count(0)
        editor=page.locator('.qa-editor');expect(editor).to_be_visible()
        expect(editor.locator('.qa-sample')).to_have_count(1)
        editor.get_by_label('Mã mẫu 1 *',exact=True).fill('SYNTHETIC-'+uuid.uuid4().hex[:8])
        editor.get_by_label('Ngày lấy mẫu 1 *',exact=True).fill(str(date.today()))
        for criterion in editor.locator('.qa-sample .qa-criterion').all():
            criterion.get_by_label(re.compile('^Kết quả thực tế')).fill('SYNTHETIC UI observation only')
            criterion.get_by_label(re.compile('^Phương pháp')).fill('Synthetic document comparison')
            criterion.get_by_label(re.compile('^Đánh giá')).select_option('PASS')
        editor.get_by_role('button',name='Lưu nháp kiểm định',exact=True).click()
        expect(editor.get_by_text('Bản nháp đã lưu.',exact=True)).to_be_visible()
        editor.get_by_label('Căn cứ ban hành quyết định *',exact=True).fill('SYNTHETIC isolated UI fixture; no real food-safety test claim')
        with page.expect_response(lambda r:'/decisions' in r.url and r.request.method=='POST') as issued:
            editor.get_by_role('button',name='Ban hành kết quả',exact=True).click()
        assert issued.value.status==201,(issued.value.status,issued.value.text())
        expect(page.locator('.qa-editor')).to_have_count(0)
    inspect(raw['id'],'input')
    raw=lot(raw['id']);assert raw['inputQuality']['status']=='APPROVED' and raw['qr'] is None and raw['status']=='RECEIVED'
    checks.append('Incoming checklist, samples, draft and issued result work in the reused QA editor; no raw-material QR')

    page.goto(base+f"/dashboard/dong-goi?lot={raw['id']}&action=transform",wait_until='domcontentloaded')
    form=page.locator('[data-tour="packer-transform-form"]');expect(form).to_be_visible()
    form.get_by_label(re.compile('^Phân hạng nguyên liệu')).fill('A')
    code=('UI-FINISHED-'+uuid.uuid4().hex[:8]).upper()
    for label,value in [('Mã lô *',code),('Quy cách đóng gói *','SYNTHETIC 1 kg bag'),('Khối lượng tịnh mỗi đơn vị (kg) *','1'),('Số đơn vị đóng gói *','10'),('Phân hạng thành phẩm *','A'),('Vị trí thành phẩm *','SYNTHETIC / Finished'),('Hao hụt xử lý (kg) *','1')]:
        form.get_by_label(label,exact=True).fill(value)
    form.locator('[name="reason"]').fill('SYNTHETIC mass balance: 11 kg input, 10 kg finished and 1 kg loss')
    with page.expect_response(lambda r:'/api/batches/transform' in r.url and r.request.method=='POST') as packed:
        form.get_by_role('button',name='Xác nhận mẻ và cập nhật kho',exact=True).click()
    assert packed.value.status==201,packed.value.text()
    finished=packed.value.json()['lots'][0]
    assert finished['code']==code,(finished['code'],code)
    expect(form).to_have_count(0)
    page.wait_for_url('**/dashboard/kho-thanh-pham?lot='+finished['id'])
    page.locator('.workflow-object-toolbar').get_by_role('link',name='Chuyển kiểm định',exact=True).click()
    submit=page.locator('[data-tour="packer-submit-form"]')
    expect(submit.locator('[name="qa_org_id"]')).to_have_value('org-packer')
    expect(submit.locator('[name="reason"]')).not_to_have_value('')
    submit.get_by_role('button',name='Xác nhận',exact=True).click();expect(submit).to_have_count(0)
    inspect(finished['id'],'finished')
    finished=lot(finished['id']);assert finished['commercialEligible'] and finished['qr']
    assert finished['qaOrgId']=='org-packer'
    checks.append('Packing enforces mass balance and inherits provenance; finished inspection stays at the same facility')
    page.goto(base+f"/dashboard/kho-thanh-pham?lot={finished['id']}",wait_until='domcontentloaded')
    expect(page.locator('[data-tour="packer-qr"] img')).to_be_visible()
    page.screenshot(path=str(args.output/'finished-qr.png'),full_page=True)
    guest=browser.new_context(reduced_motion='reduce')
    guest.add_init_script('localStorage.setItem("farmchain:onboarding:v1:guest:CUSTOMER:skip","1")')
    public=guest.new_page();public.on('pageerror',lambda e:errors.append(str(e)))
    public.goto(finished['qr']['url'],wait_until='domcontentloaded',timeout=120000)
    expect(public.locator('.consumer-shell')).to_be_visible()
    expect(public.get_by_text(code,exact=False).first).to_be_visible()
    passport=guest.request.get(base+'/api/consumer/public/trace/'+code).json()
    assert passport['qa']['decision']=='APPROVED' and root['id'] in {n['id'] for n in passport['genealogy']['nodes']}
    assert any(e['type']=='INPUT_QA_APPROVED' for e in passport['timeline'])
    assert passport['grading']['sources'][0]['grade']=='Loại 1' and passport['grading']['finished']=='A'
    assert passport['packingFacility']['name']==factory['organization']
    assert next(a for a in passport['cultivationLogs'] if a['activity']=='IRRIGATION')['data']['amount']==500
    assert next(a for a in passport['cultivationLogs'] if a['activity']=='FERTILIZER')['data']['amount']==20
    svg=guest.request.get(base+'/api/consumer/public/trace/'+code+'/qr.svg').body()
    (args.output/'real-batch-qr.svg').write_bytes(svg)
    picture=guest.new_page();picture.set_content('<img src="data:image/svg+xml;base64,'+base64.b64encode(svg).decode()+'" style="width:360px;height:360px">')
    picture.locator('img').screenshot(path=str(args.output/'real-batch-qr.png'));picture.close()
    public.goto(base+'/trace?tab=scan',wait_until='domcontentloaded')
    public.locator('input[type=file]').set_input_files(str(args.output/'real-batch-qr.png'))
    public.wait_for_url('**/trace/'+code)
    expect(public.locator('.consumer-product-hero h1')).to_be_visible()
    public.get_by_text('Hành trình sản phẩm',exact=True).click()
    public.locator('.consumer-timeline details').nth(1).locator('summary').click()
    expect(public.locator('.consumer-timeline')).to_contain_text('500')
    expect(public.locator('.consumer-timeline')).to_contain_text('SYNTHETIC organic fertilizer')
    public.screenshot(path=str(args.output/'scanned-passport.png'),full_page=True)
    checks.append('The scanner decodes the actual generated QR image and opens the persisted passport with irrigation, fertilizer, grades and facility')
    checks.append('The generated QR opens the real public passport, preserving Farmer provenance and both inspection stages')
    page.goto(base+'/dashboard/kiem-duyet?stage=records',wait_until='domcontentloaded')
    expect(page.locator('[data-tour="facility-records"]')).to_have_attribute('aria-current','page')
    expect(page.get_by_text('Hồ sơ đã xử lý',exact=True)).to_be_visible()
    page.screenshot(path=str(args.output/'quality-records.png'),full_page=True)
    assert not errors,errors
    guest.close();f.close();context.close();browser.close()
result={'status':'passed','checks':checks,'browserErrors':errors,'dataScope':'isolated test database only: '+health['database'],'finishedCode':code,'traceUrl':finished['qr']['url']}
(args.output/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
