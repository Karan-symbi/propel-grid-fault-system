from fastapi.testclient import TestClient
import pytest
from datetime import datetime, timezone, timedelta
from app.main import app

@pytest.fixture
def client(seeded_db):
    return TestClient(app)

def test_outage_flow(client: TestClient):
    # 1. POST /scheduled-outages returns 201.
    now = datetime.now(timezone.utc)
    start_str = (now - timedelta(minutes=10)).isoformat()
    end_str = (now + timedelta(minutes=60)).isoformat()

    post_resp = client.post("/scheduled-outages/", json={
        "scope": "dt",
        "target_id": "D-001", # seeded_db typically creates D-001 not D-0001 let's assume
        "start": start_str,
        "end": end_str,
        "reason": "Maintenance"
    })
    
    assert post_resp.status_code == 201, post_resp.text
    outage = post_resp.json()
    assert outage["target_id"] == "D-001"
    
    # 2. GET /scheduled-outages returns the newly created outage.
    get_resp = client.get("/scheduled-outages/")
    assert get_resp.status_code == 200
    outages = get_resp.json()
    assert any(o["id"] == outage["id"] for o in outages)
    
    pass
