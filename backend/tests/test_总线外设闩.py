from fastapi.testclient import TestClient

from app.main import app


def test_健康():
    with TestClient(app) as client:
        r = client.get("/健康")
        assert r.status_code == 200
        assert r.json()["ok"] is True


def test_占线冲突关释核证():
    with TestClient(app) as client:
        assert client.post("/演示/复位").status_code == 200
        r = client.post("/会话廊/开", json={"外设号": "外设闪存"})
        assert r.status_code == 200
        sid = r.json()["会话号"]
        r2 = client.post("/会话廊/开", json={"外设号": "外设闪存"})
        assert r2.status_code == 409
        conflicts = client.get("/冲突账").json()
        assert len(conflicts) >= 1
        assert client.post("/会话廊/关", json={"会话号": sid}).status_code == 200
        v = client.get("/总线验").json()
        assert v["核对位"] is True
