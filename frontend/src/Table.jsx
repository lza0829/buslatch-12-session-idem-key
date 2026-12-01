import React from "react";

export default function Table({ rows, cols }) {
  if (!rows?.length) return <p className="空">暂无行</p>;
  const keys = cols || Object.keys(rows[0]);
  return (
    <div className="表壳">
      <table className="表">
        <thead>
          <tr>{keys.map((k) => <th key={k}>{k}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>{keys.map((k) => <td key={k}>{String(r[k] ?? "")}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
