from fastapi.testclient import TestClient
from app.main import app

def run():
    with TestClient(app) as client:
        # First reset and seed the network
        client.post("/network/reset")
        client.post("/network/seed")
        
        # Test single POST /simulate/storm-mode
        resp = client.post("/simulate/storm-mode")
        assert resp.status_code == 200, resp.text
        data = resp.json()
        
        print("Storm Mode Data:", data)
        assert data["scenario"] == "storm_mode"
        assert data["faults_injected"] == 3
        assert data["tickets_created"] == 3
        
        faults = data["faults"]
        assert len(faults) == 3
        
        # Verify they are all different downstream poles
        poles = [f["downstream_pole"] for f in faults]
        assert len(set(poles)) == 3
        
        print("Storm Mode executed successfully. 3 independent faults, 3 tickets.")

if __name__ == "__main__":
    run()
