// Imprime um deck revealjs em PDF pelo Chrome (DevTools Protocol, sem
// dependências): espera MathJax, fontes e animações (?print-pdf) e usa o
// tamanho de página definido pelo revealjs (1600×900).
// uso: node scripts/print-pdf.mjs arquivo.html saida.pdf ["&showNotes=separate-page"]
import { spawn } from "node:child_process";
import { writeFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const [html, out, extra = ""] = process.argv.slice(2);
const CH = process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const port = 9600 + Math.floor(Math.random() * 300);
const chrome = spawn(CH, ["--headless=new", `--remote-debugging-port=${port}`, "--allow-file-access-from-files",
  `--user-data-dir=${mkdtempSync(join(tmpdir(), "nova-pdf-"))}`, "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

let ws, id = 0;
const pending = new Map();
const send = (method, params = {}) => new Promise((res) => {
  const i = ++id; pending.set(i, res);
  ws.send(JSON.stringify({ id: i, method, params }));
});

try {
  let target;
  for (let k = 0; k < 60 && !target; k++) {
    await sleep(200);
    try { target = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.type === "page"); } catch {}
  }
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((r) => ws.addEventListener("open", r));
  ws.addEventListener("message", (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m.result || m.error); pending.delete(m.id); }
  });
  await send("Page.enable");
  await send("Runtime.enable");
  await send("Page.navigate", { url: "file://" + resolve(html) + "?print-pdf" + extra });
  // espera: revealjs pronto, MathJax sem fila, fontes carregadas
  for (let k = 0; k < 120; k++) {
    await sleep(500);
    const r = await send("Runtime.evaluate", { returnByValue: true, expression:
      `!!(window.Reveal && Reveal.isReady && Reveal.isReady() && document.fonts.status === "loaded" &&
         (!window.MathJax || !MathJax.Hub || MathJax.Hub.queue.pending === 0) &&
         document.querySelector(".pdf-page"))` });
    if (r.result && r.result.value) break;
  }
  await sleep(2500);                       // animações desenham o quadro final
  const pdf = await send("Page.printToPDF", { printBackground: true, preferCSSPageSize: true,
    displayHeaderFooter: false, marginTop: 0, marginBottom: 0, marginLeft: 0, marginRight: 0 });
  writeFileSync(out, Buffer.from(pdf.data, "base64"));
} finally {
  chrome.kill();
}
