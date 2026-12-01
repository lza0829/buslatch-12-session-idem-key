import React, { useEffect, useState } from "react";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

export default function 幂等湾() {
  const [v, setV] = useState(null);
  const [键, set键] = useState("");
  const [键面, set键面] = useState(null);
  const [err, setErr] = useState("");
  const reload = () =>
    取("/幂等湾/核证").then(setV).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { reload(); }, []);
  const 查键 = () =>
    取(`/幂等湾/核证?幂等键=${encodeURIComponent(键)}`).then(set键面).catch((e) => setErr(String(e.message || e)));
  const 抹证 = () => {
    setErr("");
    递("/幂等湾/演示/抹证").then((r) => { setV(r); set键面(null); }).catch((e) => setErr(String(e.message || e)));
  };
  const 复证 = () => {
    setErr("");
    递("/幂等湾/演示/复证").then((r) => { setV(r); set键面(null); }).catch((e) => setErr(String(e.message || e)));
  };
  return (
    <div>
      <h1 className="题">幂等湾</h1>
      <p className="述">
        同票幂等臂：开会话与幂等证据同笔。同幂等键重开必须回同一会话号；有效开会话数组长度恒一；空键非万能。
        幂等键列在会话廊只读。
      </p>
      {err && <pre className="码">{err}</pre>}
      {v && (
        <>
          <p className={v.核对位 ? "通" : "断"}>
            {v.核对位 ? "核对位通过" : "核对位失败"} · 幂等证据：{v.幂等证据 ? "在" : "缺"}
          </p>
          <div className="格">
            <div className="格项"><b>{v.幂等键数}</b><span>在键幂等键数</span></div>
            <div className="格项"><b>{v.错码.双开}</b><span>双开错码</span></div>
            <div className="格项"><b>{v.错码.缺口}</b><span>缺口错码</span></div>
          </div>
          {!!v.问题?.length && <pre className="码">{v.问题.join("\n")}</pre>}
          <Table rows={v.键面} />
        </>
      )}
      <div className="行" style={{ marginTop: "0.8rem" }}>
        <input
          value={键}
          onChange={(e) => set键(e.target.value)}
          placeholder="按幂等键核证"
          style={{ background: "#0d1b26", color: "#d8e8ef", border: "1px solid #1c3342", padding: "0.45rem 0.6rem" }}
        />
        <button className="主钮" onClick={查键}>核证该键</button>
        <button className="次" onClick={reload}>刷新</button>
        <button className="次" onClick={抹证}>演示抹证（负例）</button>
        <button className="次" onClick={复证}>复证收口</button>
      </div>
      {键面 && (
        <div style={{ marginTop: "0.8rem" }}>
          <p className={键面.核对位 ? "通" : "断"}>
            键 {键面.幂等键 || "（空）"}：有效开会话 {键面.有效开会话数} · 有效租约 {键面.有效租约数} · 证据 {键面.证据有无 ? "有" : "无"}
          </p>
          {!!键面.问题?.length && <pre className="码">{键面.问题.join("\n")}</pre>}
        </div>
      )}
    </div>
  );
}
