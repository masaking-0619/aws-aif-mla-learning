import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from app.main import app
client=TestClient(app)
def test_health(): assert client.get('/api/health').json()['status']=='ok'
def test_create_and_attempt():
    payload={'exam':'A','domain':'test','prompt':'Which option?','options':['A','B'],'answer':'A','explanation':'A is correct','source':'test','approved':True}
    r=client.post('/api/questions',json=payload); assert r.status_code==200
    q=r.json()
    a=client.post(f"/api/questions/{q['id']}/attempt",json={'user_answer':'A'})
    assert a.status_code==200 and a.json()['correct'] is True
    assert client.get('/api/history').json()[0]['user_answer']=='A'
def test_import_rejects_duplicate_id():
    payload={'questions':[{'id':'stable-test-id','exam':'A','domain':'test','prompt':'Q','options':['A','B'],'answer':'A'}]}
    assert client.post('/api/questions/import',json=payload).status_code==200
    r=client.post('/api/questions/import',json=payload)
    assert r.json()['skipped_duplicates']==['stable-test-id']

def test_full_backup_and_legacy_archive():
    backup=client.get('/api/backup')
    assert backup.status_code==200
    assert backup.json()['format']=='aws-study-full-backup'
    legacy=client.post('/api/legacy/import',json={'aws_wrong':{'RAG':{'n':2}},'aws_memos':[{'text':'RAG→検索拡張生成'}]})
    assert legacy.status_code==200
    assert 'aws_wrong' in legacy.json()['saved_keys']
    assert client.get('/api/legacy/status').json()['imported'] is True

def test_structured_question_types_and_sessions():
    ordering=client.post('/api/questions/full',json={
        'exam':'A','domain':'test','prompt':'Put steps in order','kind':'ordering',
        'options':[],'answer':'ordering','structure':{'items':['A','B','C'],'correct_order':[0,1,2]},
        'approved':True
    })
    assert ordering.status_code==200
    q=ordering.json()
    assert q['kind']=='ordering'
    attempt=client.post(f"/api/questions/{q['id']}/attempt",json={'user_answer':[0,1,2]})
    assert attempt.status_code==200 and attempt.json()['correct'] is True

    matching=client.post('/api/questions/full',json={
        'exam':'A','domain':'test','prompt':'Match terms','kind':'matching',
        'options':[],'answer':'matching','structure':{'pairs':[{'left':'A','right':'1'},{'left':'B','right':'2'}]},
        'approved':True
    })
    assert matching.status_code==200
    mq=matching.json()
    assert client.post(f"/api/questions/{mq['id']}/attempt",json={'user_answer':{'A':'1','B':'2'}}).json()['correct'] is True

    case=client.post('/api/questions/full',json={
        'exam':'A','domain':'test','prompt':'Case','kind':'case','options':[],'answer':'case',
        'structure':{'scenario':'Scenario','subquestions':[{'prompt':'Q1','options':['yes','no'],'answer':'yes'},{'prompt':'Q2','options':['x','y'],'answer':'y'}]},
        'approved':True
    })
    assert case.status_code==200
    cq=case.json()
    assert client.post(f"/api/questions/{cq['id']}/attempt",json={'user_answer':{'0':'yes','1':'y'}}).json()['correct'] is True

    session=client.post('/api/sessions',json={'mode':'mock','exam':'A','config':{'count':1},'question_ids':[q['id']]})
    assert session.status_code==200
    sid=session.json()['id']
    assert client.patch(f"/api/sessions/{sid}/complete",json={'total':1,'correct':1,'score':100}).status_code==200

def test_memos_glossary_and_backup_roundtrip():
    memo=client.post('/api/memos',json={'term':'RAG','body':'RAG means retrieval augmented generation','category':'memo'})
    assert memo.status_code==200
    assert any(x['term']=='RAG' for x in client.get('/api/memos').json())
    term=client.post('/api/glossary',json={'exam':'A','domain':'test','term':'Unit test term','definition':'A definition'})
    assert term.status_code==200
    backup=client.get('/api/backup').json()
    assert any(x['term']=='RAG' for x in backup['memos'])
    assert any(x['term']=='Unit test term' for x in backup['glossary'])
    restored=client.post('/api/backup/import',json=backup)
    assert restored.status_code==200 and restored.json()['duplicates_skipped'] is True

def test_full_legacy_seed_inventory():
    import json
    from pathlib import Path
    data=json.loads((Path(__file__).resolve().parents[1]/'legacy_seed.json').read_text(encoding='utf-8'))
    assert len(data['terms'])==115
    assert len(data['questions'])==145
    kinds={q.get('kind','mc') for q in data['questions']}
    assert {'mc','ordering','matching','case'} <= kinds
    assert sum(bool(q.get('pilot')) for q in data['questions'])==15
    assert sum(bool(q.get('integrated_pilot')) for q in data['questions'])==30
    integrated=[q for q in data['questions'] if q['source']=='legacy-integrated']
    assert len(integrated)==65
    assert sum(not q.get('pilot',False) for q in integrated)==50
    scored_domains={d:sum(1 for q in integrated if not q.get('pilot',False) and q['domain']==d) for d in ['機械学習','生成AI','AWS AI','責任あるAI','ガバナンス']}
    assert list(scored_domains.values())==[10,12,14,7,7]
    assert all(q.get('approved') is True for q in data['questions'])

def test_external_import_stays_unapproved_and_edit_requires_reapproval():
    r=client.post('/api/questions/import',json={'questions':[{
        'exam':'A','domain':'test','prompt':'External import test prompt','options':['A','B'],
        'answer':'A','explanation':'Why A','approved':True
    }]})
    assert r.status_code==200
    qid=r.json()['created'][0]
    q=client.get('/api/questions/full').json()
    imported=next(x for x in q if x['id']==qid)
    assert imported['approved'] is False
    edited=client.put(f'/api/questions/{qid}/full',json={'prompt':'Edited prompt'})
    assert edited.status_code==200 and edited.json()['approved'] is False

def test_ai_generation_reports_missing_server_key(monkeypatch):
    from app import main
    monkeypatch.delenv('AI_API_KEY',raising=False)
    r=client.post('/api/ai/generate',json={'prompt':'create a practice question','count':1,'exam':'A','domain':'生成AI','kinds':['mc']})
    assert r.status_code==503

def test_legacy_wrong_terms_become_due_review_items():
    term=client.post('/api/glossary',json={'exam':'A','domain':'test','term':'Legacy review term','definition':'Legacy review definition'})
    assert term.status_code==200
    result=client.post('/api/legacy/import',json={
        'aws_wrong':{'Legacy review term':{'n':3,'ok':1,'memo':'間違えた理由','last':1760000000000}},
        'aws_memos':[{'text':'自作用語→説明','src':True}],
        'aws_hist':['old-question-id'],'aws_intHist':['old-session-id']
    })
    assert result.status_code==200
    assert result.json()['migrated']['review_questions']==2
    due=client.get('/api/review/queue?exam=A').json()
    assert any(x['topic']=='Legacy review term' for x in due)
    archive=client.get('/api/legacy/archive').json()['data']
    assert archive['aws_hist']==['old-question-id']
    assert archive['aws_intHist']==['old-session-id']

def test_openai_compatible_question_generation_is_saved_unapproved(monkeypatch):
    import json
    from app import main
    monkeypatch.setenv('AI_API_KEY','test-key')
    monkeypatch.setenv('AI_PROVIDER','openai')
    monkeypatch.setenv('AI_BASE_URL','https://mock-openai.invalid/v1')
    monkeypatch.setenv('AI_MODEL','mock-model')
    payload={'questions':[{'kind':'mc','domain':'生成AI','prompt':'Mock provider generated question','options':['A','B'],'answer':'A','explanation':'Mock explanation','difficulty':2}]}
    class FakeResponse:
        def raise_for_status(self): pass
        def json(self): return {'choices':[{'message':{'content':json.dumps(payload,ensure_ascii=False)}}]}
    class FakeClient:
        def __init__(self,*args,**kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self,*args): pass
        async def post(self,url,**kwargs):
            assert url.endswith('/chat/completions')
            return FakeResponse()
    monkeypatch.setattr(main.httpx,'AsyncClient',FakeClient)
    r=client.post('/api/ai/generate',json={'prompt':'test','count':1,'exam':'A','domain':'生成AI','kinds':['mc']})
    assert r.status_code==200
    assert r.json()['questions'][0]['approved'] is False

def test_anthropic_claude_generation_path(monkeypatch):
    import json
    from app import main
    monkeypatch.setenv('AI_API_KEY','test-key')
    monkeypatch.setenv('AI_PROVIDER','anthropic')
    monkeypatch.setenv('AI_BASE_URL','https://mock-anthropic.invalid/v1')
    monkeypatch.setenv('AI_MODEL','mock-claude')
    payload={'questions':[{'kind':'mc','domain':'生成AI','prompt':'Mock Claude generated question','options':['A','B'],'answer':'B','explanation':'Mock Claude explanation','difficulty':2}]}
    class FakeResponse:
        def raise_for_status(self): pass
        def json(self): return {'content':[{'type':'text','text':json.dumps(payload,ensure_ascii=False)}]}
    class FakeClient:
        def __init__(self,*args,**kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self,*args): pass
        async def post(self,url,headers=None,json=None):
            assert url.endswith('/messages')
            assert headers.get('anthropic-version')=='2023-06-01'
            return FakeResponse()
    monkeypatch.setattr(main.httpx,'AsyncClient',FakeClient)
    r=client.post('/api/ai/generate',json={'prompt':'test','count':1,'exam':'A','domain':'生成AI','kinds':['mc']})
    assert r.status_code==200
    assert r.json()['questions'][0]['answer']=='B'
