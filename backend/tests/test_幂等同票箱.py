"""幂等同票箱：同票幂等臂正例。

贯彻：开会话与幂等证据同笔，同一幂等键至多一枚有效开会话；
同键重开回同一会话号；空键非万能；真双线程同键对撞失败闭。
"""
import threading

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules import 会话幂等键


@pytest.fixture()
def client():
    with TestClient(app) as c:
        c.post("/演示/复位")
        yield c


def 开计数(client) -> int:
    return len([r for r in client.get("/会话廊").json() if r["态"] == "开"])


def 租计数(client) -> int:
    return len([r for r in client.get("/租约簿").json() if r["态"] == "有效"])


def test_同键重开回同一会话号(client):
    r1 = client.post("/会话廊/开", json={"外设号": "外设闪存", "幂等键": "键A"})
    assert r1.status_code == 200
    一号 = r1.json()["会话号"]
    r2 = client.post("/会话廊/开", json={"外设号": "外设闪存", "幂等键": "键A"})
    assert r2.status_code == 200
    # 幂等独句：同键重开回包同一会话号可断言。
    assert r2.json()["会话号"] == 一号
    # 有效开会话数组长度恒一，租约不虚高。
    assert 开计数(client) == 1
    assert 租计数(client) == 1
    v = client.get("/幂等湾/核证", params={"幂等键": "键A"}).json()
    assert v["有效开会话数"] == 1
    assert v["有效租约数"] == 1
    assert v["证据有无"] is True
    assert v["核对位"] is True


def test_空幂等键不得当万能键(client):
    r1 = client.post("/会话廊/开", json={"外设号": "外设传感", "幂等键": ""})
    assert r1.status_code == 200
    一号 = r1.json()["会话号"]
    # 空键不参与幂等去重；同总线第二开走争线失败闭，绝不复用第一会话。
    r2 = client.post("/会话廊/开", json={"外设号": "外设传感", "幂等键": ""})
    assert r2.status_code == 409
    assert r2.json()["detail"] != 一号
    关 = client.post("/会话廊/关", json={"会话号": 一号})
    assert 关.status_code == 200
    # 释放后空键再开应是新会话号，证明空键未被当作万能复用键。
    r3 = client.post("/会话廊/开", json={"外设号": "外设传感", "幂等键": ""})
    assert r3.status_code == 200
    assert r3.json()["会话号"] != 一号


def test_核证按幂等键交回四项(client):
    client.post("/会话廊/开", json={"外设号": "外设闪存", "幂等键": "键B"})
    v = client.get("/幂等湾/核证", params={"幂等键": "键B"}).json()
    assert set(["有效开会话数", "有效租约数", "证据有无", "核对位"]).issubset(v.keys())
    assert v == dict(v, 有效开会话数=1, 有效租约数=1, 证据有无=True, 核对位=True)
    # 总线验同屏幂等面与核对位。
    总 = client.get("/总线验").json()
    assert 总["核对位"] is True
    assert 总["幂等面"]["幂等证据"] is True


def test_真双线程同键对撞失败闭(client):
    """抹证不得连点冒充：真双线程同键对撞，至多一枚有效开会话。"""
    结果 = []
    错误 = []
    闸 = threading.Barrier(2)

    def 撞():
        try:
            闸.wait()
            r = client.post("/会话廊/开", json={"外设号": "外设闪存", "幂等键": "键撞"})
            结果.append((r.status_code, r.json()))
        except Exception as e:  # noqa: BLE001 - 线程内异常回收
            错误.append(e)

    t1 = threading.Thread(target=撞)
    t2 = threading.Thread(target=撞)
    t1.start(); t2.start(); t1.join(); t2.join()
    assert not 错误
    # 一开一成、一开被同票幂等臂挡下（同键已开则直接回原会话，无第二有效开）。
    会话号集 = {p[1]["会话号"] for p in 结果 if p[0] == 200}
    assert len(会话号集) == 1
    # 有效开会话长度恒一，租约不虚高。
    assert 开计数(client) == 1
    assert 租计数(client) == 1
    v = client.get("/幂等湾/核证", params={"幂等键": "键撞"}).json()
    assert v["有效开会话数"] == 1
    assert v["核对位"] is True


def test_幂等重开与双主争线胜出无关(client):
    """同键重开故事线独立：即便换外设入参，同键仍回原会话，不进入争线仲裁。"""
    r1 = client.post("/会话廊/开", json={"外设号": "外设闪存", "幂等键": "键C"})
    一号 = r1.json()["会话号"]
    r2 = client.post("/会话廊/开", json={"外设号": "外设串口屏", "幂等键": "键C"})
    assert r2.status_code == 200
    assert r2.json()["会话号"] == 一号
    assert 开计数(client) == 1
    # 未新增冲突账：重开没有走争线。
    assert client.get("/冲突账").json() == []
