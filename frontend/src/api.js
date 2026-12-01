const 基 = "/api";

export async function 取(path) {
  const r = await fetch(基 + path);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function 递(path, body) {
  const r = await fetch(基 + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body ?? {}),
  });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}
