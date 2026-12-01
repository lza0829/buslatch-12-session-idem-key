"""幂等缺口箱：抹证/半截负例，按已拍板的同票幂等臂收口。

- 抹证后再开整拒：写口验证据，无证据不得出现第二有效开会话。
- 半截幂等证已占开未提交：拉起仍无一，回滚不留租约。
- 抹证后真双线程双开：唯一索引缺失时长度大于一（红），复证后收口（绿）。
"""
import threading

import pytest
from fastapi.testclient import TestClient

from app.db import 连接
from app.main import app
from app.modules import 会话幂等键, 总线外设闩


@pytest.fixture()
def client():
    with TestClient(app) as c:
        c.post("/演示/复位")
        yield c


def 开计数(client) -> int:
    return len([r for r in client.get("/会话廊").json() if r["态"] == "开"])


def test_抹证后再开整拒(client):
    # 先正常同票开一枚。
    r1 = client.post("/会话廊/开", json={"外设号": "外设闪存", "幂等键": "键抹"})
    assert r1.status_code == 200
    # 抹证：幂等面切开，证据有无转 False。
    m = client.post("/幂等湾/演示/抹证").json()
    assert m["幂等证据"] is False
    # 同键再开：不是返回原会话（原会话仍在，但写口先被证据缺口整拒）。
    r2 = client.post("/会话廊/开", json={"外设号": "外设传感", "幂等键": "键抹"})
    assert r2.status_code == 409
    assert r2.json()["detail"]["错码"] == 会话幂等键.错码_幂等缺口
    # 有效开会话仍为一、败方空手：无新增会话、无新增租约。
    assert 开计数(client) == 1
    v = client.get("/幂等湾/核证", params={"幂等键": "键抹"}).json()
    assert v["有效开会话数"] == 1
    assert v["证据有无"] is False
    assert v["核对位"] is False
    # 复证后核证回绿。
    g = client.post("/幂等湾/演示/复证").json()
    assert g["幂等证据"] is True
    assert client.get("/总线验").json()["核对位"] is True


def test_半截开回滚(client):
    """半截幂等证已占开未提交：另起连接拉起仍无一，租约簿亦无残票。"""
    c = 连接()
    try:
        c.execute("BEGIN IMMEDIATE")
        ts = 总线外设闩.现在()
        c.execute(
            "INSERT INTO 租约簿(租约号,总线键,持有会话,世代,态,开时,释时) "
            "VALUES(?,?,?,?,?,?,?)",
            ("租约-半截", "板甲:SPI0", "会话-半截", 1, "有效", ts, ""),
        )
        c.execute(
            "INSERT INTO 会话廊(会话号,外设号,总线键,租约号,态,幂等键,开时,关时) "
            "VALUES(?,?,?,?,?,?,?,?)",
            ("会话-半截", "外设闪存", "板甲:SPI0", "租约-半截", "开", "键半截", ts, ""),
        )
        # 未提交即放弃，模拟进程在同票提交前倒下。
        c.rollback()
    finally:
        c.close()
    # 经 API 拉起：半截票不可见，库内无一残留。
    assert 开计数(client) == 0
    assert client.get("/租约簿").json() == []
    # 同一键仍可干净开成首枚。
    r = client.post("/会话廊/开", json={"外设号": "外设闪存", "幂等键": "键半截"})
    assert r.status_code == 200
    assert 开计数(client) == 1


def test_抹证后真双线程双开长度大于一红(client):
    """红证：抹掉唯一索引后，真双线程同键裸写会冒出两枚有效开会话。

    应用写口在无证据时整拒；这里下探到存储层，用两枚独立连接真双线程对撞，
    证明幂等证据（部分唯一索引）才是最终闸门。复证后同票臂重新收口（绿）。
    """
    client.post("/幂等湾/演示/抹证")
    错误 = []
    闸 = threading.Barrier(2)

    def 裸撞(外设号, 总线键):
        c = 连接()
        try:
            闸.wait()
            ts = 总线外设闩.现在()
            c.execute("BEGIN IMMEDIATE")
            c.execute(
                "INSERT INTO 租约簿(租约号,总线键,持有会话,世代,态,开时,释时) "
                "VALUES(?,?,?,?,?,?,?)",
                (f"租约-{外设号}", 总线键, f"会话-{外设号}", 1, "有效", ts, ""),
            )
            c.execute(
                "INSERT INTO 会话廊(会话号,外设号,总线键,租约号,态,幂等键,开时,关时) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (f"会话-{外设号}", 外设号, 总线键, f"租约-{外设号}", "开", "键红", ts, ""),
            )
            c.execute(
                "UPDATE 总线台 SET 占用态=?, 持有租约=?, 更新时=? WHERE 总线键=?",
                ("占用", f"租约-{外设号}", ts, 总线键),
            )
            c.commit()
        except Exception as e:  # noqa: BLE001
            c.rollback()
            错误.append(e)
        finally:
            c.close()

    t1 = threading.Thread(target=裸撞, args=("外设闪存", "板甲:SPI0"))
    t2 = threading.Thread(target=裸撞, args=("外设传感", "板甲:I2C1"))
    t1.start(); t2.start(); t1.join(); t2.join()
    assert not 错误
    # 无证据闸门：两枚同键有效开会话并存（红）。
    assert 开计数(client) == 2
    v = client.get("/幂等湾/核证", params={"幂等键": "键红"}).json()
    assert v["证据有无"] is False
    assert v["有效开会话数"] > 1
    assert v["核对位"] is False
    # 复位脏数据后复证，同票臂收口回绿：同键重开回同一会话号。
    client.post("/演示/复位")
    g = client.post("/幂等湾/演示/复证").json()
    assert g["幂等证据"] is True
    r1 = client.post("/会话廊/开", json={"外设号": "外设闪存", "幂等键": "键红"})
    r2 = client.post("/会话廊/开", json={"外设号": "外设传感", "幂等键": "键红"})
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r2.json()["会话号"] == r1.json()["会话号"]
    assert 开计数(client) == 1


def test_错码幂等双开同屏(client):
    """真双线程同键对撞：无论败方走索引拒绝还是回原会话，有效开会话长度恒一。

    两种调度都是正确收口；这里只断言安全不变量，错码路径由下一条确定性用例钉死。
    """
    结果 = []
    错误 = []
    闸 = threading.Barrier(2)

    def 撞(外设号):
        c = 连接()
        try:
            闸.wait()
            结果.append(总线外设闩.开会话(c, 外设号, "键码"))
        except 会话幂等键.幂等异常 as e:
            错误.append(e)
        finally:
            c.close()

    # 两枚不同空闲总线上的外设、同一幂等键：争的是幂等键而非总线。
    t1 = threading.Thread(target=撞, args=("外设闪存",))
    t2 = threading.Thread(target=撞, args=("外设传感",))
    t1.start(); t2.start(); t1.join(); t2.join()
    # 不变量：恰一枚有效开会话、一枚租约；败方要么收错码要么回同会话号，绝不二开。
    assert 开计数(client) == 1
    号集 = {r["会话号"] for r in 结果}
    if 错误:
        assert len(错误) == 1
        assert 错误[0].错码 == 会话幂等键.错码_幂等双开
        assert len(结果) == 1
    else:
        assert len(号集) == 1
    v = client.get("/幂等湾/核证").json()
    assert v["错码"]["双开"] == 会话幂等键.错码_幂等双开
    assert v["错码"]["缺口"] == 会话幂等键.错码_幂等缺口
    assert client.get("/总线验").json()["核对位"] is True


def test_幂等双开错码确定性触发(client):
    """锁持有手法确定性钉死唯一索引失败闭：败方必收幂等双开错码且空手。"""
    import time

    放行 = threading.Event()
    持锁错误 = []

    def 胜方持锁():
        c = 连接()
        try:
            c.execute("BEGIN IMMEDIATE")
            ts = 总线外设闩.现在()
            c.execute(
                "INSERT INTO 租约簿(租约号,总线键,持有会话,世代,态,开时,释时) "
                "VALUES(?,?,?,?,?,?,?)",
                ("租约-胜", "板甲:SPI0", "会话-胜", 1, "有效", ts, ""),
            )
            c.execute(
                "INSERT INTO 会话廊(会话号,外设号,总线键,租约号,态,幂等键,开时,关时) "
                "VALUES(?,?,?,?,?,?,?,?)",
                ("会话-胜", "外设闪存", "板甲:SPI0", "租约-胜", "开", "键定", ts, ""),
            )
            c.execute(
                "UPDATE 总线台 SET 占用态=?, 持有租约=?, 更新时=? WHERE 总线键=?",
                ("占用", "租约-胜", ts, "板甲:SPI0"),
            )
            # 未提交：对败方不可见，但其 BEGIN IMMEDIATE 会被写锁挡住。
            放行.set()
            time.sleep(0.8)
            c.commit()
        except Exception as e:  # noqa: BLE001
            持锁错误.append(e)
            c.rollback()
        finally:
            c.close()

    t = threading.Thread(target=胜方持锁)
    t.start()
    放行.wait()
    c = 连接()
    try:
        with pytest.raises(会话幂等键.幂等异常) as ei:
            # 不同总线（I2C1 空闲），只争幂等键；胜方提交后撞部分唯一索引。
            总线外设闩.开会话(c, "外设传感", "键定")
        assert ei.value.错码 == 会话幂等键.错码_幂等双开
    finally:
        c.close()
        t.join()
    assert not 持锁错误
    # 败方空手：仅胜方一枚有效开会话、一枚有效租约。
    assert 开计数(client) == 1
    assert len([r for r in client.get("/租约簿").json() if r["态"] == "有效"]) == 1
    assert client.get("/总线验").json()["核对位"] is True
