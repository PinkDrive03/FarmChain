from test_upgrade import client_for


def test_customer_english_public_answers_and_evidence():
    with client_for() as customer:
        questions=[
            ("Where was this product grown?","Public origins:"),
            ("Who produced it?","Public producer organizations:"),
            ("When was it harvested?","Source lot harvest dates:"),
            ("Which stages has it been through?",""),
            ("What were the inspection results?","Public inspection result:"),
            ("Which certificates are currently valid?",""),
            ("Has the data been verified on Blockchain?","The latest event"),
            ("Is this product recalled?","No active recall"),
        ]
        for question,prefix in questions:
            response=customer.post('/api/public/trace/XOAI-001/assistant',json={"question":question,"locale":"en"},headers={"Accept-Language":"en"})
            assert response.status_code==200,response.text
            payload=response.json()
            assert payload['status']=='PUBLIC_RECORD_ANSWER' and payload['references']
            assert payload['answer'].startswith(prefix),payload


def test_ai_language_context_does_not_leak_between_requests():
    with client_for() as customer:
        for locale,expected in [('en','English'),('vi','Vietnamese'),('en','English')]:
            r=customer.post('/api/public/trace/XOAI-001/assistant',json={'question':'Please summarize the available records without predictions'},headers={'Accept-Language':locale})
            assert r.status_code==200,r.text
            data=r.json()
            assert data['status']=='AI_UNAVAILABLE'
            assert data['data']['responseLanguage']==expected
