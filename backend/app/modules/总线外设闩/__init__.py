"""板级总线占用租约与驱动会话主链。"""
from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone

from app.modules import 会话幂等键


class 闩异常(Exception):
    pass


def 现在() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 新号(前缀: str) -> str:
    return f"{前缀}-{uuid.uuid4().hex[:10]}"


def 初始化(c) -> None:
    c.executescript(
        """
CREATE TABLE IF NOT EXISTS 板卡册 (
  板号 TEXT PRIMARY KEY,
  名 TEXT NOT NULL,
  入册时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 总线台 (
  总线键 TEXT PRIMARY KEY,
  板号 TEXT NOT NULL,
  总线名 TEXT NOT NULL,
  协议 TEXT NOT NULL,
  占用态 TEXT NOT NULL DEFAULT '空闲',
  持有租约 TEXT NOT NULL DEFAULT '',
  冻结 TEXT NOT NULL DEFAULT '否',
  更新时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 外设册 (
  外设号 TEXT PRIMARY KEY,
  板号 TEXT NOT NULL,
  总线键 TEXT NOT NULL,
  名 TEXT NOT NULL,
  地址摘要 TEXT NOT NULL,
  入册时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 租约簿 (
  租约号 TEXT PRIMARY KEY,
  总线键 TEXT NOT NULL,
  持有会话 TEXT NOT NULL,
  世代 INTEGER NOT NULL DEFAULT 1,
  态 TEXT NOT NULL DEFAULT '有效',
  开时 TEXT NOT NULL,
  释时 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 会话廊 (
  会话号 TEXT PRIMARY KEY,
  外设号 TEXT NOT NULL,
  总线键 TEXT NOT NULL,
  租约号 TEXT NOT NULL DEFAULT '',
  态 TEXT NOT NULL DEFAULT '关',
  幂等键 TEXT NOT NULL DEFAULT '',
  开时 TEXT NOT NULL DEFAULT '',
  关时 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 冲突账 (
  冲突号 TEXT PRIMARY KEY,
  总线键 TEXT NOT NULL,
  败方会话 TEXT NOT NULL,
  胜出租约 TEXT NOT NULL DEFAULT '',
  错码 TEXT NOT NULL,
  记时 TEXT NOT NULL
);
"""
    )
    # 同票幂等臂：开会话与幂等证据同库，证据为非空键部分唯一索引。
    会话幂等键.初始化(c)


def 演示复位(c) -> dict:
    初始化(c)
    for t in ("冲突账", "会话廊", "租约簿", "外设册", "总线台", "板卡册"):
        c.execute(f"DELETE FROM {t}")
    # 清表后干净重建幂等证据：先去旧态再建证，保证复位即同票臂在岗。
    c.execute(f"DROP INDEX IF EXISTS {会话幂等键.幂等索引}")
    会话幂等键.初始化(c)
    ts = 现在()
    c.execute("INSERT INTO 板卡册(板号,名,入册时) VALUES(?,?,?)", ("板甲", "主控板甲", ts))
    c.execute("INSERT INTO 板卡册(板号,名,入册时) VALUES(?,?,?)", ("板乙", "扩展板乙", ts))
    buses = [
        ("板甲:SPI0", "板甲", "SPI0", "SPI"),
        ("板甲:I2C1", "板甲", "I2C1", "I2C"),
        ("板甲:UART0", "板甲", "UART0", "UART"),
        ("板乙:SPI0", "板乙", "SPI0", "SPI"),
    ]
    for 键, 板, 名, 协议 in buses:
        c.execute(
            "INSERT INTO 总线台(总线键,板号,总线名,协议,占用态,持有租约,冻结,更新时) VALUES(?,?,?,?,?,?,?,?)",
            (键, 板, 名, 协议, "空闲", "", "否", ts),
        )
    peri = [
        ("外设闪存", "板甲", "板甲:SPI0", "片外闪存", "0x00"),
        ("外设传感", "板甲", "板甲:I2C1", "温湿度", "0x40"),
        ("外设串口屏", "板甲", "板甲:UART0", "串口屏", "tty"),
        ("外设乙闪", "板乙", "板乙:SPI0", "乙板闪存", "0x00"),
    ]
    for 号, 板, 键, 名, 址 in peri:
        c.execute(
            "INSERT INTO 外设册(外设号,板号,总线键,名,地址摘要,入册时) VALUES(?,?,?,?,?,?)",
            (号, 板, 键, 名, 址, ts),
        )
    c.commit()
    return 总览(c)


def 总览(c) -> dict:
    return {
        "板卡数": c.execute("SELECT COUNT(*) FROM 板卡册").fetchone()[0],
        "总线数": c.execute("SELECT COUNT(*) FROM 总线台").fetchone()[0],
        "外设数": c.execute("SELECT COUNT(*) FROM 外设册").fetchone()[0],
        "占用总线": c.execute("SELECT COUNT(*) FROM 总线台 WHERE 占用态='占用'").fetchone()[0],
        "开会话": c.execute("SELECT COUNT(*) FROM 会话廊 WHERE 态='开'").fetchone()[0],
        "有效租约": c.execute("SELECT COUNT(*) FROM 租约簿 WHERE 态='有效'").fetchone()[0],
        "冲突行": c.execute("SELECT COUNT(*) FROM 冲突账").fetchone()[0],
    }


def 开会话(c, 外设号: str, 幂等键: str = "") -> dict:
    幂等键 = 幂等键 or ""
    p = c.execute("SELECT * FROM 外设册 WHERE 外设号=?", (外设号,)).fetchone()
    if not p:
        raise 闩异常("外设不存在")
    # 快速失败：无证据且带键时不必排队拿写锁。权威检查在写锁内再做一次。
    if 幂等键:
        会话幂等键.验证据(c)
    # 同键重开回原会话：幂等重开故事线与双主争线胜出无关。空键不查、非万能。
    old = 会话幂等键.取旧开会话(c, 幂等键)
    if old is not None:
        return dict(old)
    ts = 现在()
    # 双开并发须失败闭：立即写锁串行化，配合部分唯一索引做最终闸门。
    try:
        c.execute("BEGIN IMMEDIATE")
        # 权威证据闸门：持写锁期间任何连接都无法抹证，闭合检查与写入间的竞态。
        if 幂等键:
            会话幂等键.验证据(c)
        bus = c.execute(
            "SELECT * FROM 总线台 WHERE 总线键=?", (p["总线键"],)
        ).fetchone()
        if not bus:
            raise 闩异常("总线不存在")
        if bus["冻结"] == "是":
            raise 闩异常("总线已冻结")
        if bus["占用态"] == "占用" and bus["持有租约"]:
            会话号 = 新号("会话")
            冲突号 = 新号("冲突")
            # 败方空手：态='关'、无租约；带非空键仍受部分唯一索引约束。
            c.execute(
                "INSERT INTO 会话廊(会话号,外设号,总线键,租约号,态,幂等键,开时,关时) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (会话号, 外设号, p["总线键"], "", "关", 幂等键, "", ts),
            )
            c.execute(
                "INSERT INTO 冲突账(冲突号,总线键,败方会话,胜出租约,错码,记时) "
                "VALUES(?,?,?,?,?,?)",
                (冲突号, p["总线键"], 会话号, bus["持有租约"], "总线已占用", ts),
            )
            会话幂等键.提交同票(c)
            raise 闩异常("总线已占用")
        会话号 = 新号("会话")
        租约号 = 新号("租约")
        # 开会话与幂等证据同笔：租约、会话（含幂等键）、总线占用同事务提交。
        c.execute(
            "INSERT INTO 租约簿(租约号,总线键,持有会话,世代,态,开时,释时) "
            "VALUES(?,?,?,?,?,?,?)",
            (租约号, p["总线键"], 会话号, 1, "有效", ts, ""),
        )
        c.execute(
            "INSERT INTO 会话廊(会话号,外设号,总线键,租约号,态,幂等键,开时,关时) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (会话号, 外设号, p["总线键"], 租约号, "开", 幂等键, ts, ""),
        )
        c.execute(
            "UPDATE 总线台 SET 占用态=?, 持有租约=?, 更新时=? WHERE 总线键=?",
            ("占用", 租约号, ts, p["总线键"]),
        )
        会话幂等键.提交同票(c)
    except 闩异常:
        c.rollback()
        raise
    except 会话幂等键.幂等异常:
        # 提交同票已回滚；保持失败闭向上抛错码。
        raise
    except sqlite3.IntegrityError as e:
        # 唯一索引在语句期即拦下双开败方：回滚并翻译成幂等双开错码。
        c.rollback()
        raise 会话幂等键.幂等异常(
            会话幂等键.错码_幂等双开,
            f"幂等双开：同一幂等键已有有效开会话（{e}）",
            幂等键,
        ) from e
    except sqlite3.OperationalError as e:
        # 争锁失败闭：不留半截，统一 409。
        c.rollback()
        raise 闩异常(f"并发争锁失败闭：{e}") from e
    except Exception:
        c.rollback()
        raise
    return {
        "会话号": 会话号,
        "租约号": 租约号,
        "总线键": p["总线键"],
        "态": "开",
        "幂等键": 幂等键,
    }


def 关会话(c, 会话号: str) -> dict:
    s = c.execute("SELECT * FROM 会话廊 WHERE 会话号=?", (会话号,)).fetchone()
    if not s:
        raise 闩异常("会话不存在")
    if s["态"] != "开":
        raise 闩异常("会话未开")
    ts = 现在()
    租约号 = s["租约号"]
    c.execute(
        "UPDATE 会话廊 SET 态=?, 关时=? WHERE 会话号=?",
        ("关", ts, 会话号),
    )
    if 租约号:
        c.execute(
            "UPDATE 租约簿 SET 态=?, 释时=? WHERE 租约号=?",
            ("已释", ts, 租约号),
        )
        bus = c.execute("SELECT * FROM 总线台 WHERE 总线键=?", (s["总线键"],)).fetchone()
        if bus and bus["持有租约"] == 租约号:
            c.execute(
                "UPDATE 总线台 SET 占用态=?, 持有租约=?, 更新时=? WHERE 总线键=?",
                ("空闲", "", ts, s["总线键"]),
            )
    c.commit()
    return {"会话号": 会话号, "态": "关", "释租约": 租约号}


def 演示占线(c) -> dict:
    演示复位(c)
    return 开会话(c, "外设闪存")


def 核证(c) -> dict:
    占用 = [
        dict(r)
        for r in c.execute("SELECT * FROM 总线台 WHERE 占用态='占用'").fetchall()
    ]
    开 = [
        dict(r)
        for r in c.execute("SELECT * FROM 会话廊 WHERE 态='开'").fetchall()
    ]
    租 = [
        dict(r)
        for r in c.execute("SELECT * FROM 租约簿 WHERE 态='有效'").fetchall()
    ]
    问题 = []
    租映射 = {r["租约号"]: r for r in 租}
    开会话映射 = {r["会话号"]: r for r in 开}
    for b in 占用:
        租约号 = b["持有租约"]
        if not 租约号 or 租约号 not in 租映射:
            问题.append(f"总线{b['总线键']}占用但无有效租约")
            continue
        t = 租映射[租约号]
        if t["总线键"] != b["总线键"]:
            问题.append(f"租约{租约号}总线键漂移")
        if t["持有会话"] not in 开会话映射:
            问题.append(f"租约{租约号}持有会话未开")
        else:
            s = 开会话映射[t["持有会话"]]
            if s["租约号"] != 租约号:
                问题.append(f"会话{s['会话号']}租约号不一致")
            if s["总线键"] != b["总线键"]:
                问题.append(f"会话{s['会话号']}总线键不一致")
    for s in 开:
        if not s["租约号"] or s["租约号"] not in 租映射:
            问题.append(f"开会话{s['会话号']}无有效租约")
    for t in 租:
        bus = c.execute("SELECT * FROM 总线台 WHERE 总线键=?", (t["总线键"],)).fetchone()
        if not bus or bus["占用态"] != "占用" or bus["持有租约"] != t["租约号"]:
            问题.append(f"有效租约{t['租约号']}未反映在总线占用")
    # 幂等面：同一非空幂等键至多一枚有效开会话；证据须在。
    幂等面 = 会话幂等键.幂等核证(c)
    问题.extend(幂等面["问题"])
    return {
        "核对位": len(问题) == 0,
        "问题": 问题,
        "占用总线数": len(占用),
        "开会话数": len(开),
        "有效租约数": len(租),
        "幂等面": 幂等面,
    }
