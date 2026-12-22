const {execSync} = require("child_process");
const foto = n => execSync(`adb exec-out screencap -p > r/${n}.png`);
const dormir = s => new Promise(r => setTimeout(r, s * 1000));
(async () => {
  const paginas = await (await fetch("http://localhost:9222/json")).json();
  const ws = new WebSocket(paginas.find(x => x.url.startsWith("http://127.0.0.1")).webSocketDebuggerUrl), espera = {};
  await new Promise(r => ws.onopen = r);
  let n = 0;
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id) espera[d.id](d); else if (d.method === "Runtime.exceptionThrown") console.log("ERROR DE PÁGINA", JSON.stringify(d.params.exceptionDetails).slice(0, 400)); };
  const cdp = (method, params = {}) => new Promise(r => { espera[++n] = r; ws.send(JSON.stringify({id: n, method, params})); });
  await cdp("Runtime.enable");
  const p = {
    async evaluate(f, x) {
      const r = (await cdp("Runtime.evaluate", {expression: `(${f})(${JSON.stringify(x === undefined ? null : x)})`, awaitPromise: true, returnByValue: true, userGesture: true})).result;
      if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
      return r.result.value;
    },
    async waitForFunction(f, x, o) { const t = Date.now(); while (!await p.evaluate(f, x)) { if (Date.now() - t > o.timeout) throw Error("tardó demasiado: " + f); await dormir(1); } },
    click: q => p.evaluate(q => document.querySelector(q).click(), q),
  };
  await p.waitForFunction(() => !!window.atras, null, {timeout: 120000});
  const pedir = (r, d) => p.evaluate(([r, d]) => pedir(r, d).catch(e => ({fallo: e.message})), [r, d]);
  await dormir(3); foto("02-inicio");
  console.log("ajustes", JSON.stringify(await pedir("/ajustes")));
  // YouTube de verdad
  for (const url of ["https://www.youtube.com/playlist?list=PLzH6n4zXuckpfMu_4Ff8E7Z1behQks5ba", "https://youtu.be/jNQXAc9IVRw"]) {
    const t = Date.now(), r = await pedir("/lista", {url});
    console.log("lista", url, (Date.now() - t) / 1000 + " s", JSON.stringify(r).slice(0, 500));
  }
  await p.evaluate(() => { encolar([{url: "https://youtu.be/jNQXAc9IVRw", titulo: "Video de YouTube"}]); });
  await dormir(3); foto("03-youtube");
  await p.evaluate(() => alElegir("Prueba.mp4"));
  await dormir(40); foto("04-cola"); console.log("cola", JSON.stringify(await pedir("/cola")));
  execSync("adb shell input keyevent HOME"); await dormir(4); execSync("adb shell cmd statusbar expand-notifications"); await dormir(3); foto("05-notificacion");
  execSync("adb shell cmd statusbar collapse"); execSync("adb shell am start -n cl.kadmiel.karasonic.app/.Principal"); await dormir(2);
  await pedir("/letra/instalar", {});
  let antes = "";
  for (let i = 0; i < 400; i++) {
    const c = (await pedir("/cola")).cola || [], a = await pedir("/ajustes");
    const l = c.map(f => f.titulo + ": " + (f.error || f.paso)).join(" | ") + " | modelo " + JSON.stringify(a.instalando);
    if (l !== antes) console.log(new Date().toISOString().slice(11, 19), antes = l);
    if (!c.some(f => f.ocupado) && !a.instalando.activo) break;
    await dormir(4);
  }
  const canciones = (await pedir("/biblioteca")).canciones; console.log("canciones", JSON.stringify(canciones));
  await p.click("nav button[data-v=canciones]"); await dormir(2); foto("06-canciones");
  if (!canciones.length) process.exit();
  await p.evaluate(j => abrir(j), canciones.at(-1).job); await dormir(4); foto("07-editor");
  console.log("letra antes", await p.evaluate(() => letra()));
  if (await p.evaluate(() => info.tiene_modelo)) {
    await p.evaluate(() => cambiarFuente("whisper")); await dormir(3); await p.waitForFunction(() => !armando, null, {timeout: 300000});
    console.log("escuchada", await p.evaluate(() => letra() + "\n" + $("ed-err").textContent));
  }
  if (!await p.evaluate(() => letra())) { await p.evaluate(() => cambiarFuente("propia", "It always seems like\ntime stands still\nwhen I'm with you")); await dormir(2); }
  await p.evaluate(() => { est.tono = 2; est.tam = "grande"; est.color = "calipso"; armar(false); }); const t = Date.now(); await dormir(2);
  await p.waitForFunction(() => !armando, null, {timeout: 600000}); console.log("video en", (Date.now() - t) / 1000, "s", await p.evaluate(() => JSON.stringify([info.video, $("ed-err").textContent])));
  await dormir(4); foto("08-karaoke");
  await p.evaluate(() => $("guardar").click()); await dormir(4); foto("09-guardado");
  console.log("galería", execSync("adb shell ls -l /sdcard/Movies/KaraSonic; adb shell content query --uri content://media/external/video/media --projection _display_name:is_pending").toString());
  await p.evaluate(() => $("compartir").click()); await dormir(4); foto("10-compartir"); execSync("adb shell input keyevent BACK"); await dormir(2);
  console.log("mp3", JSON.stringify(await pedir("/pista/" + canciones.at(-1).job, {tono: 0})));
  execSync(`adb shell am start -a android.intent.action.SEND -t text/plain --es android.intent.extra.TEXT "https://youtu.be/jNQXAc9IVRw" cl.kadmiel.karasonic.app/.Principal`); await dormir(6); foto("11-compartido");
  process.exit();
})().catch(e => { console.log("FALLÓ", e); foto("90-fallo"); process.exit(1); });
