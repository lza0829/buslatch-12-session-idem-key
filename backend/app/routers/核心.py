from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db import 连接
from app.modules import 总线外设闩, 会话幂等键

api = APIRouter()


def 行(r):
    return dict(r) if r is not None else None


@api.get("/健康")
def 健康():
    return {"ok": True, "服务": "总线闩"}


@api.get("/总览")
def 总览():
    c = 连接()
    try:
        return 总线外设闩.总览(c)
    finally:
        c.close()


@api.get("/空桩")
def 空桩列表():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 空桩 ORDER BY 名").fetchall()]
    c.close()
    return rows


@api.get("/板卡册")
def 列板卡():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 板卡册 ORDER BY 板号").fetchall()]
    c.close()
    return rows


@api.get("/总线台")
def 列总线():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 总线台 ORDER BY 总线键").fetchall()]
    c.close()
    return rows


@api.get("/外设册")
def 列外设():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 外设册 ORDER BY 外设号").fetchall()]
    c.close()
    return rows


@api.get("/租约簿")
def 列租约():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 租约簿 ORDER BY 开时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/会话廊")
def 列会话():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 会话廊 ORDER BY 开时 DESC, 会话号").fetchall()]
    c.close()
    return rows


@api.get("/冲突账")
def 列冲突():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 冲突账 ORDER BY 记时 DESC").fetchall()]
    c.close()
    return rows


class 开会话入(BaseModel):
    外设号: str
    幂等键: str = ""


@api.post("/会话廊/开")
def 开会话(body: 开会话入):
    c = 连接()
    try:
        return 总线外设闩.开会话(c, body.外设号, body.幂等键)
    except 会话幂等键.幂等异常 as e:
        # 幂等双开错码同屏：409 且体带错码，便于冲突账/核证面对照。
        raise HTTPException(409, detail={"错码": e.错码, "消息": e.消息, "幂等键": e.幂等键}) from e
    except 总线外设闩.闩异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


class 关会话入(BaseModel):
    会话号: str


@api.post("/会话廊/关")
def 关会话(body: 关会话入):
    c = 连接()
    try:
        return 总线外设闩.关会话(c, body.会话号)
    except 总线外设闩.闩异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/演示/复位")
def 演示复位():
    c = 连接()
    try:
        return 总线外设闩.演示复位(c)
    finally:
        c.close()


@api.post("/演示/占线")
def 演示占线():
    c = 连接()
    try:
        return 总线外设闩.演示占线(c)
    except 总线外设闩.闩异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/总线验")
def 总线验():
    c = 连接()
    try:
        return 总线外设闩.核证(c)
    finally:
        c.close()


@api.get("/幂等湾/核证")
def 幂等核证(幂等键: str = ""):
    """幂等湾专属：按幂等键交回有效开会话数、租约数、证据有无、核对位。"""
    c = 连接()
    try:
        return 会话幂等键.幂等核证(c, 幂等键)
    finally:
        c.close()


@api.post("/幂等湾/演示/抹证")
def 幂等演示抹证():
    """负例夹具：抹掉幂等唯一索引，随后再开须整拒（缺口幂等收口）。"""
    c = 连接()
    try:
        c.execute(f"DROP INDEX IF EXISTS {会话幂等键.幂等索引}")
        c.commit()
        return 会话幂等键.幂等核证(c)
    finally:
        c.close()


@api.post("/幂等湾/演示/复证")
def 幂等演示复证():
    """复证：严格重建幂等证据；脏数据未清时显式失败，不静默掩盖红态。"""
    c = 连接()
    try:
        会话幂等键.复证(c)
        c.commit()
        return 会话幂等键.幂等核证(c)
    except 会话幂等键.幂等异常 as e:
        c.rollback()
        raise HTTPException(409, detail={"错码": e.错码, "消息": e.消息}) from e
    finally:
        c.close()
