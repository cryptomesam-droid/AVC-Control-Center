import hashlib, hmac, json, time
from fastapi.testclient import TestClient
from app import agent

import pytest

@pytest.fixture(autouse=True)
def isolated_nonce_db(monkeypatch, tmp_path):
    monkeypatch.setattr(agent, "_NONCE_DB", tmp_path / "agent-state" / "nonces.sqlite3")



def signed(secret, body, nonce):
    ts = str(int(time.time()))
    msg = ts.encode() + b'.' + nonce.encode() + b'.' + body
    sig = hmac.new(secret.encode(), msg, hashlib.sha256).hexdigest()
    return {'X-AVC-Timestamp': ts, 'X-AVC-Nonce': nonce, 'X-AVC-Signature': sig}


def test_agent_rejects_missing_secret(monkeypatch):
    monkeypatch.setattr(agent, '_SECRET', '')
    client = TestClient(agent.app)
    response = client.post('/v1/operations', content=b'{"project":"example","action":"status"}')
    assert response.status_code == 503


def test_agent_rejects_invalid_signature(monkeypatch):
    monkeypatch.setattr(agent, '_SECRET', 'x' * 40)
    client = TestClient(agent.app)
    response = client.post('/v1/operations', content=b'{"project":"example","action":"status"}',
                           headers={'X-AVC-Timestamp': str(int(time.time())),
                                    'X-AVC-Nonce': 'abcdefghijklmnop', 'X-AVC-Signature': 'bad'})
    assert response.status_code == 401


def test_agent_rejects_unsupported_action(monkeypatch, tmp_path):
    secret = 's' * 40
    monkeypatch.setattr(agent, '_SECRET', secret)
    monkeypatch.setattr(agent, '_PROJECTS_DIR', tmp_path)
    (tmp_path / 'example').mkdir()
    (tmp_path / 'example' / 'compose.yaml').write_text('services: {}')
    client = TestClient(agent.app)
    body = json.dumps({'project': 'example', 'action': 'shell'}).encode()
    response = client.post('/v1/operations', content=body,
                           headers={**signed(secret, body, 'abcdefghijklmnop'), 'Content-Type': 'application/json'})
    assert response.status_code == 422


def test_agent_uses_allowlisted_project_and_action(monkeypatch, tmp_path):
    secret = 's' * 40
    monkeypatch.setattr(agent, '_SECRET', secret)
    monkeypatch.setattr(agent, '_PROJECTS_DIR', tmp_path)
    (tmp_path / 'node-a').mkdir()
    (tmp_path / 'node-a' / 'compose.yaml').write_text('services: {}')
    calls = []
    monkeypatch.setattr(agent, '_docker', lambda args: calls.append(args) or {'ok': True, 'returncode': 0, 'stdout': '', 'stderr': ''})
    client = TestClient(agent.app)
    body = json.dumps({'project': 'node-a', 'action': 'start'}).encode()
    response = client.post('/v1/operations', content=body,
                           headers={**signed(secret, body, 'abcdefghijklmnopq'), 'Content-Type': 'application/json'})
    assert response.status_code == 200
    assert calls and calls[0][-3:] == ['up', '-d', '--remove-orphans']


def test_agent_rejects_replayed_nonce(monkeypatch, tmp_path):
    secret = 's' * 40
    monkeypatch.setattr(agent, '_SECRET', secret)
    monkeypatch.setattr(agent, '_PROJECTS_DIR', tmp_path)
    (tmp_path / 'node-a').mkdir()
    (tmp_path / 'node-a' / 'compose.yaml').write_text('services: {}')
    monkeypatch.setattr(agent, '_docker', lambda args: {'ok': True, 'returncode': 0, 'stdout': '', 'stderr': ''})
    client = TestClient(agent.app)
    body = json.dumps({'project': 'node-a', 'action': 'status'}).encode()
    headers = {**signed(secret, body, 'replaynonce123456'), 'Content-Type': 'application/json'}
    assert client.post('/v1/operations', content=body, headers=headers).status_code == 200
    assert client.post('/v1/operations', content=body, headers=headers).status_code == 409


def test_nonce_replay_store_persists_and_rejects_duplicate(monkeypatch, tmp_path):
    db_path = tmp_path / "state" / "nonces.sqlite3"
    monkeypatch.setattr(agent, "_NONCE_DB", db_path)
    assert agent._consume_nonce("persistent-nonce-123", int(time.time()) + 300) is True
    # A second call uses a fresh SQLite connection, as it would after a process restart.
    assert agent._consume_nonce("persistent-nonce-123", int(time.time()) + 300) is False
    assert db_path.exists()
