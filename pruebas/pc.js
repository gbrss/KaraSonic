// Maneja la página dentro de la ventana real, por el puerto de depuración de WebView2
const fs = require("fs"), dormir = s => new Promise(r => setTimeout(r, s * 1000));
(async () => {
  const lista = async () => (await fetch("http://127.0.0.1:9222/json")).json();
  const ws = new WebSocket((await lista()).find(x => x.url.startsWith("http://127.0.0.1") && !x.url.includes("/pantalla")).webSocketDebuggerUrl), espera = {};
  await new Promise(r => ws.onopen = r); let n = 0;
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id) espera[d.id](d); else if (d.method === "Runtime.exceptionThrown") console.log("ERROR DE PÁGINA", JSON.stringify(d.params.exceptionDetails).slice(0, 400)); };
  const cdp = (method, params = {}, sessionId) => new Promise(r => { espera[++n] = r; ws.send(JSON.stringify({id: n, method, params, sessionId})); setTimeout(() => r({}), 120000); });
  const sesiones = []; ws.addEventListener("message", m => { const d = JSON.parse(m.data); if (d.method === "Target.attachedToTarget") sesiones.push(d.params.sessionId); });
  await cdp("Runtime.enable");
  const ev = async f => { const r = (await cdp("Runtime.evaluate", {expression: `(${f})()`, awaitPromise: true, returnByValue: true, userGesture: true})).result; if (r.exceptionDetails) console.log("FALLÓ", f.toString().slice(0, 90), r.exceptionDetails.exception?.description); return r.result?.value; };
  const foto = async n => fs.writeFileSync(`r/${n}.png`, Buffer.from((await cdp("Page.captureScreenshot")).result.data, "base64"));
  const hasta = async (f, s) => { const t = Date.now(); while (!await ev(f)) { if (Date.now() - t > s * 1000) { console.log("TARDÓ DEMASIADO", f.toString()); return false; } await dormir(1); } return Math.round((Date.now() - t) / 1000); };
  if (process.argv[2] === "1") {
    console.log("ventana", await ev(() => [innerWidth, innerHeight, devicePixelRatio, navigator.userAgent].join(" ")));
    console.log("equipo", await ev(() => pedir("/equipo").then(JSON.stringify, e => e.message)), await ev(() => pedir("/ajustes").then(JSON.stringify, e => e.message)));
    const ps = c => require("child_process").execSync(c, {encoding: "utf8"});
    await ev(() => encolar({archivos: ["C:\\ks\\Canción de prueba.mp4"]})); await dormir(12); await foto("03-preparando");
    console.log("pedidos de energía:", ps("powercfg /requests").split(/\r?\n\r?\n/).find(x => x.startsWith("SYSTEM")));
    await ev(() => windows("min"));
    console.log("canción lista en", await hasta(() => biblio.length > 0 || antes && [...antes.values()].some(f => f.error), 1500), "s", await ev(() => JSON.stringify([...antes.values()])));
    console.log(ps("powershell -File pruebas\\volver.ps1")); await dormir(2);
    console.log("pedidos al terminar:", ps("powercfg /requests").split(/\r?\n\r?\n/).find(x => x.startsWith("SYSTEM")));
    await dormir(3); await foto("04-lista"); await ev(() => abrir(biblio[0].job)); await dormir(2);
    console.log("letra", await ev(() => letra()));
    await ev(() => { if (!lineas.length) { lineas = leer("[00:02.00] It always seems like\n[00:05.00] time stands still"); pintarLetra(); cambio(); } est.voz = 0.2; pintarEstilo(); cambio(true); }); await dormir(2);
    await ev(() => { irA(Math.max(0, lineas[0].t - 0.5)); tocar(); }); await dormir(3);
    console.log("sincronía", await ev(() => [aPista.currentTime, aVoz.currentTime, vid.currentTime, vid.videoWidth, aPista.paused, $("estado").textContent].join(" ")));
  }
  if (process.argv[2] === "2") {
    await ev(() => pausar());
    await ev(() => { $("duo").click(); lineas.forEach((l, i) => l.v = i % 3 + 1); pintarLetra(); cambio(); est.formato = "v"; est.calidad = "1080"; pintarEstilo(); pintarFinal(); cambio(true); modo("vivo"); });
    await dormir(2); await ev(() => irA(lineas[0].t + 1)); await dormir(1); await foto("05-duo-vertical");
    await ev(() => armar()); await hasta(() => !armando && !!info.video, 400); await dormir(3); await foto("05-video-vertical");
    console.log("vertical", await ev(() => [info.video, vid.videoWidth, vid.videoHeight, letra()].join(" ")));
    await ev(() => { est.formato = "h"; est.calidad = "720"; pintarFinal(); cambio(true); modo("vivo"); });
    await ev(() => armar()); console.log("video en", await hasta(() => !armando && !!info.video, 400), "s"); await dormir(2); await foto("05-video");
    await ev(() => { document.querySelector("#final .p").click(); }); await hasta(() => sala && sala.pantalla, 30); await dormir(3);
    console.log("pantallas", (await lista()).map(x => x.url).join(" "), await ev(() => JSON.stringify(sala)));
  }
  if (process.argv[2] === "3") {
    await cdp("Target.setAutoAttach", {autoAttach: true, waitForDebuggerOnStart: false, flatten: true});
    await dormir(1); console.log("sala tras cerrar", await ev(() => JSON.stringify(sala)), "avisos:", await ev(() => $("avisos").innerText)); await foto("06-enlace");
    console.log("búsqueda:", await ev(() => pedir("/buscar", {texto: "rick astley never gonna give you up"}).then(r => JSON.stringify(r.videos.slice(0, 3)), e => e.message)));
    await ev(() => ver("crear")); await ev(() => { $("url").value = "rick astley never gonna give you up"; alEscribir(); $("preparar").click(); });
    await hasta(() => !!document.querySelector("#hoja .sel"), 60); await ev(() => document.querySelector("#hoja .sel span").click()); await dormir(9); await foto("06-reproductor");
    console.log("reproductor", await ev(() => [document.querySelector(".repro iframe").src, document.querySelector(".repro").offsetHeight, document.querySelector("#hoja .p:last-child").offsetHeight].join(" ")));
    for (const [n, u] of [["a", "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"], ["b", "https://www.youtube.com/embed/dQw4w9WgXcQ"], ["c", "https://www.youtube.com/embed/aqz-KE-bpKQ"], ["d", "https://www.youtube-nocookie.com/embed/M7lc1UVf-VE"]]) {
      await ev(`() => { const x = "${u}"; const f = document.querySelector(".repro iframe"), r = window.__r = {}; window.onmessage = e => { try { const d = JSON.parse(e.data); if (d.event === "onError") r.error = d.info; if (d.info && typeof d.info === "object") { if ("playerState" in d.info) r.estado = d.info.playerState; if ("currentTime" in d.info) r.t = d.info.currentTime; if (d.info.videoData && d.info.videoData.errorCode) r.codigo = d.info.videoData.errorCode; } } catch (_) {} };
        f.onload = () => [1, 2, 3, 4].forEach(k => setTimeout(() => f.contentWindow.postMessage(JSON.stringify({event: "listening", id: 1, channel: "widget"}), "*"), k * 700)); f.src = x + "?autoplay=1&rel=0&enablejsapi=1"; }`);
      await dormir(14); await foto("07-" + n); console.log("jugador", n, await ev(() => JSON.stringify(window.__r)));
      const expr = "(()=>{const v=document.querySelector('video');return JSON.stringify([location.href.slice(0,60),v&&v.currentTime,v&&v.paused,v&&v.readyState,document.body.innerText.slice(0,200)])})()";
      for (const id of sesiones) console.log("dentro", n, (await cdp("Runtime.evaluate", {expression: expr, returnByValue: true}, id)).result?.result?.value);
      const hijos = (await cdp("Page.getFrameTree")).result.frameTree.childFrames || [];
      for (const h of hijos) { const c = (await cdp("Page.createIsolatedWorld", {frameId: h.frame.id})).result?.executionContextId; console.log("marco", n, h.frame.url.slice(0, 60), c && (await cdp("Runtime.evaluate", {expression: expr, returnByValue: true, contextId: c})).result?.result?.value); }
      console.log("sesiones", sesiones.length, "marcos", hijos.length); }
    console.log("origen", await ev(() => location.href));
    await ev(() => { cerrarHoja(); $("url").value = ""; alEscribir(); });
    console.log("dentro de YouTube:", await ev(() => pedir("/lista", {url: "https://youtu.be/dQw4w9WgXcQ"}).then(r => JSON.stringify(r).slice(0, 200), e => e.message)));
    await ev(() => cerrarEditor()); await ev(() => ver("canciones")); await dormir(1);
    for (const key of ["ArrowRight", "Enter"]) for (const type of ["keyDown", "keyUp"]) await cdp("Input.dispatchKeyEvent", {type, key, code: key, windowsVirtualKeyCode: key === "Enter" ? 13 : 39});
    await dormir(2); console.log("flecha y Enter abren", await ev(() => !$("editor").hidden && $("titulo").textContent)); await ev(() => cerrarEditor()); await ev(() => ver("canciones")); await dormir(1); await foto("07-canciones"); await ev(() => ver("ajustes")); await dormir(2); await foto("08-ajustes");
    console.log("versión", await ev(() => $("version").textContent)); await ev(() => windows("max")); await dormir(1); await foto("09-maximizada"); await ev(() => windows("max")); await dormir(1);
    ev(() => { cerrar(); }); await dormir(1);
  }
  if (process.argv[2] === "4") { console.log("antes", await ev(() => JSON.stringify([version, hayNueva, innerWidth, innerHeight, devicePixelRatio]))); await foto("20-crear"); await ev(() => windows("actualizar")); }
  if (process.argv[2] === "5") { console.log("después", await ev(() => JSON.stringify([version, hayNueva, biblio.map(c => c.titulo)]))); }
  process.exit();
})().catch(e => { console.log("FALLÓ", e); process.exit(1); });
