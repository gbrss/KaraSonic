(async () => {
  const paginas = await (await fetch("http://localhost:9222/json")).json();
  const ws = new WebSocket(paginas.find(x => x.url.startsWith("http://127.0.0.1")).webSocketDebuggerUrl);
  await new Promise(r => ws.onopen = r);
  const ev = e => new Promise(r => { ws.onmessage = m => r(JSON.parse(m.data).result.result.value); ws.send(JSON.stringify({id: 1, method: "Runtime.evaluate", params: {expression: e, returnByValue: true}})); });
  console.log("botón:", await ev(`ver("ajustes"); $("nueva").textContent`));
  await ev(`window.pasos = []; const f = window.alActualizar; window.alActualizar = (p, e) => { pasos.push(e || p); f(p, e); }; A.actualizar()`);
  await new Promise(r => setTimeout(r, 6000));
  console.log("avance:", await ev(`JSON.stringify([pasos.slice(0, 3), pasos.slice(-3)])`));
  process.exit();
})();
