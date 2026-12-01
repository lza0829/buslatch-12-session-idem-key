import React, { useEffect, useState } from "react";
import { 取, 递 } from "../api.js";

export default function 入口() {
  const [ov, setOv] = useState(null);
  const [err, setErr] = useState("");
  const reload = () => 取("/总览").then(setOv).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { reload(); }, []);
  return (
    <div>
      <section className="入口英雄">
        <h1 className="巨">总线闩</h1>
        <p className="辅">先复位演示板卡与总线，再占 SPI0；同总线第二开应落冲突账；关闭会话后总线验应通过。</p>
      </section>
      <h2 className="题">操作台</h2>
      <p className="述">演示按钮走主链：复位 → 占线 → 争线冲突 → 关释 → 核证。</p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <button className="次" onClick={() => 递("/演示/复位").then(reload).catch((e) => setErr(String(e.message || e)))}>演示复位</button>
        <button className="主钮" onClick={() => 递("/演示/占线").then(reload).catch((e) => setErr(String(e.message || e)))}>演示占线</button>
        <button className="次" onClick={reload}>刷新总览</button>
      </div>
      {ov && (
        <div className="格">
          {Object.entries(ov).map(([k, v]) => (
            <div className="格项" key={k}><b>{String(v)}</b><span>{k}</span></div>
          ))}
        </div>
      )}
    </div>
  );
}
