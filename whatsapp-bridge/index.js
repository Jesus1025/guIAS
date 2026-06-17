/**
 * Puente WhatsApp privado para Guías Profes (whatsapp-web.js).
 *
 * NO es la API oficial de Meta: mantiene una sesión propia (login por QR) y le
 * habla a la app Python por HTTP. Hace 4 cosas:
 *   1. Recibe mensajes y los postea a  POST {API_URL}/webhook/bridge
 *   2. POST /send       -> envía un texto
 *   3. POST /send-file  -> envía un archivo (PDF/HTML) en base64
 *   4. POST /html-to-pdf-> convierte HTML a PDF con el Chromium de puppeteer
 *
 * Todas las rutas (menos la salud) exigen el header X-Bridge-Token.
 */
const express = require("express");
const qrcode = require("qrcode-terminal");
const { Client, LocalAuth, MessageMedia } = require("whatsapp-web.js");

const PORT = parseInt(process.env.BRIDGE_PORT || "8191", 10);
const API_URL = (process.env.API_URL || "http://localhost:8190").replace(/\/$/, "");
const TOKEN = process.env.WHATSAPP_BRIDGE_TOKEN || "bridge-dev-token";

let listo = false;

const client = new Client({
  authStrategy: new LocalAuth({ dataPath: "./.wwebjs_auth" }),
  puppeteer: {
    headless: true,
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"],
  },
});

client.on("qr", (qr) => {
  console.log("\n📱 Escanea este QR con WhatsApp (Dispositivos vinculados):\n");
  qrcode.generate(qr, { small: true });
});

client.on("ready", () => {
  listo = true;
  console.log("✅ WhatsApp conectado. Puente listo en el puerto " + PORT);
  reportarEstado(true);
});

client.on("disconnected", (r) => {
  listo = false;
  console.log("⚠️  WhatsApp desconectado:", r);
  reportarEstado(false);
});

// ---- Mensajes entrantes ----
client.on("message", async (msg) => {
  try {
    if (msg.from.endsWith("@g.us")) return;          // ignora grupos
    if (msg.isStatus) return;                         // ignora estados
    const texto = (msg.body || "").trim();
    if (!texto) return;                               // por ahora solo texto

    const phone = msg.from.replace(/@c\.us$/, "");
    const resp = await postJSON(`${API_URL}/webhook/bridge`, {
      from: phone, message: texto, wa_message_id: msg.id ? msg.id._serialized : null,
    });
    // La app responde y envía archivos de forma proactiva; si trae un reply
    // inmediato, lo mandamos igual.
    if (resp && resp.reply) await msg.reply(resp.reply);
  } catch (e) {
    console.error("Error procesando mensaje:", e.message);
  }
});

// ---- Servidor HTTP (la app Python le habla aquí) ----
const app = express();
app.use(express.json({ limit: "30mb" }));

function authOk(req, res) {
  if (req.headers["x-bridge-token"] !== TOKEN) {
    res.status(403).json({ error: "token inválido" });
    return false;
  }
  return true;
}
const chatId = (to) => (to.includes("@") ? to : `${to.replace(/\D/g, "")}@c.us`);

app.get("/health", (_req, res) => res.json({ ok: true, listo }));

app.post("/send", async (req, res) => {
  if (!authOk(req, res)) return;
  try {
    await client.sendMessage(chatId(req.body.to), String(req.body.message || ""));
    res.json({ ok: true });
  } catch (e) {
    res.status(500).json({ ok: false, error: e.message });
  }
});

app.post("/send-file", async (req, res) => {
  if (!authOk(req, res)) return;
  try {
    const { to, filename, mimetype, data, caption } = req.body;
    const media = new MessageMedia(mimetype || "application/octet-stream", data, filename);
    await client.sendMessage(chatId(to), media, {
      caption: caption || "", sendMediaAsDocument: true,
    });
    res.json({ ok: true });
  } catch (e) {
    res.status(500).json({ ok: false, error: e.message });
  }
});

app.post("/html-to-pdf", async (req, res) => {
  if (!authOk(req, res)) return;
  let page;
  try {
    const browser = client.pupBrowser || (client.pupPage && client.pupPage.browser());
    if (!browser) throw new Error("navegador no disponible (WhatsApp aún no inicia)");
    page = await browser.newPage();
    await page.setContent(req.body.html || "", { waitUntil: "networkidle0", timeout: 60000 });
    const pdf = await page.pdf({
      format: "Legal", printBackground: true,
      margin: { top: "1cm", bottom: "1cm", left: "1cm", right: "1cm" },
    });
    res.set("Content-Type", "application/pdf").send(pdf);
  } catch (e) {
    res.status(500).json({ ok: false, error: e.message });
  } finally {
    if (page) await page.close().catch(() => {});
  }
});

function reportarEstado(conectado) {
  postJSON(`${API_URL}/webhook/estado`, { conectado }).catch(() => {});
}
async function postJSON(url, body) {
  try {
    const r = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Bridge-Token": TOKEN },
      body: JSON.stringify(body),
    });
    return await r.json().catch(() => null);
  } catch (e) {
    console.error("postJSON error:", e.message);
    return null;
  }
}

app.listen(PORT, () => console.log(`🌐 Puente HTTP escuchando en :${PORT}`));
client.initialize();
