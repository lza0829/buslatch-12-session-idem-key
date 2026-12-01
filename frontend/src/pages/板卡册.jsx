import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";
import Table from "../Table.jsx";

export default function 板卡册() {
  const [rows, setRows] = useState([]);
  useEffect(() => { 取("/板卡册").then(setRows); }, []);
  return (
    <div>
      <h1 className="题">板卡册</h1>
      <p className="述">已入册板卡。总线与外设挂在板号下，禁止跨板串租约。</p>
      <Table rows={rows} />
    </div>
  );
}
