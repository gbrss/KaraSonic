// Maneja la ventana real por el puerto de depuración de Chromium
const fs = require("fs"), dormir = s => new Promise(r => setTimeout(r, s * 1000));
const lista = async () => (await Promise.all([9222, 9223].map(async n => { try { return await (await fetch(`http://127.0.0.1:${n}/json`)).json(); } catch (e) { return []; } }))).flat();
async function conectar(filtro, s = 90) {
  let t; for (let i = 0; i < s && !(t = (await lista()).find(filtro)); i++) await dormir(1);
  if (!t) throw Error("no apareció la ventana: " + (await lista()).map(x => x.url).join(" "));
  const ws = new WebSocket(t.webSocketDebuggerUrl), espera = {}; let n = 0;
  await new Promise(r => ws.onopen = r);
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id) espera[d.id](d); else if (d.method === "Runtime.exceptionThrown") console.log("ERROR DE PÁGINA", JSON.stringify(d.params.exceptionDetails).slice(0, 400)); };
  const cdp = (method, params = {}) => new Promise(r => { espera[++n] = r; ws.send(JSON.stringify({id: n, method, params})); setTimeout(() => r({}), 30000); });
  await cdp("Runtime.enable");
  const ev = async f => { const r = (await cdp("Runtime.evaluate", {expression: typeof f === "string" ? f : `(${f})()`, awaitPromise: true, returnByValue: true, userGesture: true})).result || {}; if (r.exceptionDetails) console.log("FALLÓ", String(f).slice(0, 90), r.exceptionDetails.exception?.description); return r.result?.value; };
  const foto = async n => { const r = await cdp("Page.captureScreenshot"); if (r.result) fs.writeFileSync(`r/${n}.png`, Buffer.from(r.result.data, "base64")); };
  const hasta = async (f, s) => { const t = Date.now(); while (!await ev(f)) { if (Date.now() - t > s * 1000) { console.log("TARDÓ DEMASIADO", String(f)); return false; } await dormir(1); } return Math.round((Date.now() - t) / 1000); };
  return {ev, foto, hasta, cdp};
}
const principal = x => x.type === "page" && x.url.startsWith("http://127.0.0.1") && !x.url.includes("/pantalla");
(async () => {
  let p = await conectar(principal);
  await dormir(5);
  console.log("inicio", await p.ev(() => JSON.stringify([LINUX, $("cabeza").hidden, $("version").textContent, document.createElement("video").canPlayType('video/mp4; codecs="avc1.42E01E, mp4a.40.2"'), navigator.userAgent.slice(-60)])));
  await p.foto("01-crear");
  await p.ev(`encolar({archivos: [${JSON.stringify(process.argv[2])}]})`);
  console.log("canción lista en", await p.hasta(() => biblio.length > 0 || antes && [...antes.values()].some(f => f.error), 900), "s", await p.ev(() => JSON.stringify([...antes.values()])));
  await p.ev(() => abrir(biblio[0].job)); await dormir(3);
  console.log("letra oída:", await p.ev(() => letra().slice(0, 200)));
  await p.ev(() => { if (!lineas.length) { lineas = leer("[00:01.00] It always seems like\n[00:03.00] time stands still"); pintarLetra(); cambio(); } est.voz = 0.2; pintarEstilo(); cambio(true); });
  await p.ev(() => armar()); console.log("video en", await p.hasta(() => !armando && !!info.video, 300), "s"); await dormir(3);
  console.log("video", await p.ev(() => JSON.stringify([info.video, vid.videoWidth, vid.videoHeight, vid.readyState, vid.error && vid.error.message])));
  await p.foto("02-editor");
  await p.ev(() => { document.querySelector("#final .p").click(); });
  const s = await conectar(x => x.url.includes("/pantalla?cerrar"), 40); await dormir(7);
  console.log("pantalla", await s.ev(() => JSON.stringify([innerWidth, innerHeight, document.querySelector("video").currentTime, document.querySelector("video").paused, document.querySelector("#salir").hidden])));
  await s.foto("03-pantalla");
  s.ev(() => { document.querySelector("#salir").click(); }); await dormir(5);
  console.log("tras cerrar la pantalla", (await lista()).filter(x => x.type === "page").map(x => x.url).join(" "), await p.ev(() => JSON.stringify(sala)));
  console.log("búsqueda", await p.ev(() => pedir("/buscar", {texto: "never gonna give you up"}).then(r => r.videos.length + " resultados", e => e.message)));
  await p.ev(() => { ver("comunidad"); }); await dormir(6); await p.foto("04-comunidad"); console.log("comunidad:", await p.ev(() => $("com-lista").innerText.replace(/\n+/g, " | ")));
  await p.ev(() => ver("ajustes")); await dormir(3); await p.foto("04-ajustes");
  console.log("ajustes", await p.ev(() => $("v-ajustes").innerText.replace(/\n+/g, " | ")));
  console.log("la encontró sola:", await p.ev(() => !$("hay-nueva").hidden && hayNueva.version));
  await p.ev(() => $("nueva").click()); await dormir(3); console.log("actualización", await p.ev(() => $("nueva").textContent));
  p.ev(() => { windows("actualizar"); }); await dormir(12);
  p = await conectar(principal); await dormir(5);
  console.log("después de actualizar", await p.ev(() => JSON.stringify([$("version").textContent, biblio.map(c => c.titulo)])));
  await p.ev(() => ver("canciones")); await dormir(2); await p.foto("05-canciones");
  p.cdp("Browser.close"); await dormir(3);
  process.exit(0);
})().catch(e => { console.log("FALLO", e.message); process.exit(1); });
