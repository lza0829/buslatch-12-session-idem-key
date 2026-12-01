"""会话幂等键。

贯彻「同票幂等臂」：开会话与幂等证据同笔落账——
会话廊上对非空幂等键建立部分唯一索引，同一幂等键至多一枚有效（态='开'）
会话；证据随开会话同事务提交，证据可由核证面切开。

硬约束：
- 开会话与幂等键索引同票：证据写入即建在同一事务内，半截开一律回滚。
- 双开并发须失败闭：唯一索引是最终闸门，撞键败方回滚、空手而归。
- 空幂等键不得当万能键：部分索引只覆盖非空键，空键不参与幂等去重。
- 抹证（删索引）后再开整拒：写口先验证据，无证据不得出现第二有效开会话。
"""
from __future__ import annotations

import sqlite3

# 幂等证据：非空幂等键上的部分唯一索引，保证同键至多一枚有效开会话。
幂等索引 = "ux_会话廊_幂等键_开"
# 错码
错码_幂等双开 = "幂等双开"
错码_幂等缺口 = "幂等证据缺口"


class 幂等异常(Exception):
    """幂等面失败闭异常，携带错码与键，供路由统一回 409。"""

    def __init__(self, 错码: str, 消息: str, 幂等键: str = ""):
        super().__init__(消息)
        self.错码 = 错码
        self.消息 = 消息
        self.幂等键 = 幂等键


def 初始化(c) -> None:
    """建立幂等证据（部分唯一索引）。

    只建不删：索引生命周期由抹证/复证口专管，避免复位路径误删证据。
    库中若已存在同键双开脏数据，建索引失败则保持无索引态，
    交由写口证据闸门整拒，绝不让半截索引悬空。
    """
    try:
        c.execute(
            f"""
CREATE UNIQUE INDEX IF NOT EXISTS {幂等索引}
ON 会话廊(幂等键) WHERE 态='开' AND 幂等键 <> ''
"""
        )
    except sqlite3.IntegrityError:
        # 脏数据（同键多枚有效开会话）下无法建证：保持无证据，写口将整拒。
        pass


def 复证(c) -> None:
    """严格复证：脏数据上重建唯一索引须显式失败，不静默掩盖红态。"""
    try:
        c.execute(
            f"""
CREATE UNIQUE INDEX IF NOT EXISTS {幂等索引}
ON 会话廊(幂等键) WHERE 态='开' AND 幂等键 <> ''
"""
        )
    except sqlite3.IntegrityError as e:
        raise 幂等异常(
            错码_幂等缺口,
            f"复证失败：存在同键多枚有效开会话，须先复位清脏再复证（{e}）",
        ) from e


def 证据在否(c) -> bool:
    """幂等面是否仍持有唯一索引证据。"""
    row = c.execute(
        "SELECT 1 FROM sqlite_master WHERE type='index' AND name=?",
        (幂等索引,),
    ).fetchone()
    return row is not None


def 验证据(c) -> None:
    """写口前置闸门：抹证后再开整拒，不许在无证据时双开。"""
    if not 证据在否(c):
        raise 幂等异常(错码_幂等缺口, "幂等证据缺口：幂等唯一索引缺失，开会话整拒")


def 取旧开会话(c, 幂等键: str):
    """同键重开回原会话；空键不查、绝不当万能键。"""
    if not 幂等键:
        return None
    return c.execute(
        "SELECT * FROM 会话廊 WHERE 幂等键=? AND 态='开'", (幂等键,)
    ).fetchone()


def 提交同票(c) -> None:
    """开会话事务提交：唯一索引撞键即幂等双开，失败闭回滚。"""
    try:
        c.commit()
    except sqlite3.IntegrityError as e:
        c.rollback()
        raise 幂等异常(错码_幂等双开, f"幂等双开：同一幂等键已有有效开会话（{e}）") from e
    except sqlite3.OperationalError as e:
        # 写锁竞争由 busy_timeout 兜底；仍拿不到锁则按失败闭处理，不留半截。
        if "locked" in str(e) or "busy" in str(e):
            c.rollback()
            raise 幂等异常(错码_幂等双开, f"幂等双开：并发争锁失败闭（{e}）") from e
        c.rollback()
        raise


def 键面(c, 幂等键: str) -> dict:
    """核证按幂等键交回：有效开会话数、租约数、证据有无、核对位。"""
    开会话 = c.execute(
        "SELECT * FROM 会话廊 WHERE 幂等键=? AND 态='开'", (幂等键,)
    ).fetchall()
    会话号集 = [r["会话号"] for r in 开会话]
    租约数 = 0
    if 会话号集:
        占位 = ",".join("?" for _ in 会话号集)
        租约数 = c.execute(
            f"SELECT COUNT(*) FROM 租约簿 WHERE 态='有效' AND 持有会话 IN ({占位})",
            会话号集,
        ).fetchone()[0]
    有证据 = 证据在否(c)
    问题 = []
    if not 有证据:
        问题.append(f"幂等键{幂等键}：幂等证据（唯一索引）缺失")
    if len(开会话) > 1:
        问题.append(f"幂等键{幂等键}：有效开会话数={len(开会话)}，大于一")
    return {
        "幂等键": 幂等键,
        "有效开会话数": len(开会话),
        "有效租约数": 租约数,
        "证据有无": 有证据,
        "核对位": len(问题) == 0,
        "问题": 问题,
    }


def 幂等核证(c, 幂等键: str = "") -> dict:
    """幂等湾专属核证：单键回键面，无参回全键面与总核对位。"""
    if 幂等键:
        return 键面(c, 幂等键)
    有证据 = 证据在否(c)
    行集 = c.execute(
        "SELECT 幂等键, COUNT(*) AS n FROM 会话廊 "
        "WHERE 态='开' AND 幂等键 <> '' GROUP BY 幂等键"
    ).fetchall()
    键面集 = [键面(c, r["幂等键"]) for r in 行集]
    问题 = []
    if not 有证据:
        问题.append("幂等证据（部分唯一索引）缺失：同键双开失去最终闸门")
    for k in 键面集:
        问题.extend(k["问题"])
    return {
        "幂等证据": 有证据,
        "键面": 键面集,
        "幂等键数": len(键面集),
        "核对位": len(问题) == 0,
        "问题": 问题,
        "错码": {"双开": 错码_幂等双开, "缺口": 错码_幂等缺口},
    }
