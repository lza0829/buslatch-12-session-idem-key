import React, { useEffect, useState } from "react";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

export default function 会话廊() {
  const [rows, setRows] = useState([]);
  const [外设号, set外设号] = useState("外设闪存");
  const [幂等键, set幂等键] = useState("");
  const [回声, set回声] = useState("");
  const [err, setErr] = useState("");
  const reload = () => 取("/会话廊").then(setRows);
  useEffect(() => { reload(); }, []);
  const 开 = () => {
    setErr("");
    set回声("");
    递("/会话廊/开", { 外设号, 幂等键 })
      .then((r) => {
        set回声(`回包会话号：${r.会话号}（态：${r.态}）`);
        reload();
      })
      .catch((e) => { setErr(String(e.message || e)); reload(); });
  };
  const 关 = (会话号) => {
    setErr("");
    递("/会话廊/关", { 会话号 }).then(reload).catch((e) => setErr(String(e.message || e)));
  };
  return (
    <div>
      <h1 className="题">会话廊</h1>
      <p className="述">开会话占租约；同总线第二开失败闭落冲突账。同一非空幂等键重开回同一会话号，幂等键列只读。</p>
      {err && <pre className="码">{err}</pre>}
      {回声 && <p className="通">{回声}</p>}
      <div className="行">
        <input value={外设号} onChange={(e) => set外设号(e.target.value)} style={{ background: "#0d1b26", color: "#d8e8ef", border: "1px solid #1c3342", padding: "0.45rem 0.6rem" }} />
        <input
          value={幂等键}
          onChange={(e) => set幂等键(e.target.value)}
          placeholder="幂等键（空=不复用）"
          style={{ background: "#0d1b26", color: "#d8e8ef", border: "1px solid #1c3342", padding: "0.45rem 0.6rem" }}
        />
        <button className="主钮" onClick={开}>开会话</button>
        <button className="次" onClick={reload}>刷新</button>
      </div>
      <Table rows={rows} />
      <div className="行" style={{ marginTop: "0.8rem" }}>
        {rows.filter((r) => r.态 === "开").map((r) => (
          <button key={r.会话号} className="次" onClick={() => 关(r.会话号)}>关闭 {r.会话号}</button>
        ))}
      </div>
    </div>
  );
}
