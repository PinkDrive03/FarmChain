"""Synthetic observations issued through real APIs, only inside isolated test databases."""
import uuid
from app.farming import today


def input_result(client, lot, verdict="APPROVED"):
    work=client.get('/api/qa/workspace').json()
    case=next(r for r in work['requests'] if r['lot']['id']==lot['id'] and r['stage']=='INPUT')
    return issue_result(client,case,verdict)


def issue_result(client,case,verdict="APPROVED"):
    r=client.post(f"/api/qa/requests/{case['id']}/accept",json={
        'expected_version':case['version'],'reason':'SYNTHETIC fixture: accept inspection'})
    assert r.status_code==200,r.text
    case=r.json()['request']
    check=next(c for c in client.get('/api/qa/workspace').json()['checklists'] if c['id']==case['checklistId'])
    draft={'samples':[{'code':'SYNTHETIC-'+uuid.uuid4().hex[:12],'sampled_on':str(today()),
        'results':[{'item_id':i['id'],'actual_value':'Synthetic test observation only',
            'method':'Synthetic document comparison','assessment':'PASS' if verdict=='APPROVED' else 'FAIL',
            'threshold':i['definition'].get('threshold') or '', 'unit':i['definition'].get('unit') or '',
            'reference':check['source'] or 'Isolated test fixture'} for i in check['items']]}],
        'comment':'SYNTHETIC TEST DATABASE ONLY','evidence_ids':[]}
    r=client.put(f"/api/qa/requests/{case['id']}/draft",json={'expected_version':case['version'],'draft':draft})
    assert r.status_code==200,r.text
    case=r.json()['request']
    payload={'expected_version':case['version'],'expected_lot_version':case['lot']['version'],
        'decision':verdict,'reason':'SYNTHETIC observation issued for automated regression only'}
    key=str(uuid.uuid4())
    r=client.post(f"/api/qa/requests/{case['id']}/decisions",json=payload,headers={'Idempotency-Key':key})
    assert r.status_code==201,r.text
    again=client.post(f"/api/qa/requests/{case['id']}/decisions",json=payload,headers={'Idempotency-Key':key})
    assert again.status_code==201 and again.json()==r.json()
    return r.json()['lot']
