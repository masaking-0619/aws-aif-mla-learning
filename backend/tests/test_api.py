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
def test_import_rejects_duplicate_id():
    payload={'questions':[{'id':'stable-test-id','exam':'A','domain':'test','prompt':'Q','options':['A','B'],'answer':'A'}]}
    assert client.post('/api/questions/import',json=payload).status_code==200
    r=client.post('/api/questions/import',json=payload)
    assert r.json()['skipped_duplicates']==['stable-test-id']
