/* Light Gözcü service for the hosted demo (D-023).
 *
 * The full detector (MiniLM second stage, ~1.5 GB image) does not fit a free host, so the live demo
 * screens tool output with Gözcü's first stage: the same TF-IDF + SVM weights and segment logic the
 * service uses, exported to model.json and run by gozcu.js (the file the web demo runs). It speaks the
 * service's API, POST /detect/batch and GET /health, so the gateway does not know the difference;
 * borderline texts, which the full service would pass to MiniLM, are decided here by the first stage.
 * Nothing sent is stored or logged.
 */
"use strict";
const http = require("http");
const fs = require("fs");
const path = require("path");
const { Detector } = require("./gozcu.js");

const model = JSON.parse(fs.readFileSync(path.join(__dirname, "model.json"), "utf8"));
const det = new Detector(model);
const THRESHOLD = process.env.PIDETECT_THRESHOLD ? +process.env.PIDETECT_THRESHOLD : det.threshold;
const MAX_ITEMS = 64, MAX_CHARS = +(process.env.PIDETECT_MAX_CHARS || 8000), MAX_BODY = 1 << 20;

function verdict(item) {
  const r = det.detect(String(item.text));
  const out = { score: +r.score.toFixed(6), label: r.score >= THRESHOLD ? "attack" : "benign", escalated: false,
    language: r.language, model_version: r.model_version, threshold: THRESHOLD };
  if (item.explain) {
    out.top_segment = { text: r.top.text, score: +r.score.toFixed(6), whole_text: r.top.whole_text, segments: r.top.segments };
  }
  return out;
}
const send = (res, status, body) => { res.writeHead(status, { "Content-Type": "application/json" }); res.end(JSON.stringify(body)); };

http.createServer((req, res) => {
  if (req.method === "GET" && req.url === "/health") return send(res, 200, { status: "ok", model_version: det.version + "+first-stage", threshold: THRESHOLD });
  if (req.method !== "POST" || req.url !== "/detect/batch") return send(res, 404, { detail: "not found" });
  let size = 0; const chunks = [];
  req.on("data", (c) => { size += c.length; if (size > MAX_BODY) { send(res, 413, { detail: "too large" }); req.destroy(); } else chunks.push(c); });
  req.on("end", () => {
    if (res.writableEnded) return;
    let body;
    try { body = JSON.parse(Buffer.concat(chunks).toString("utf8")); } catch (e) { return send(res, 422, { detail: "invalid json" }); }
    const items = body && Array.isArray(body.items) ? body.items : null;
    if (!items || !items.length || items.length > MAX_ITEMS || items.some((x) => !x || typeof x.text !== "string" || !x.text.length)) return send(res, 422, { detail: "items: 1 to 64 objects with a non-empty text" });
    if (items.some((x) => Array.from(x.text).length > MAX_CHARS)) return send(res, 413, { detail: `text longer than ${MAX_CHARS} characters` });
    send(res, 200, { results: items.map(verdict) });
  });
}).listen(+(process.env.PORT || 8000), "0.0.0.0", () => console.log(`light detector on :${process.env.PORT || 8000}, threshold ${THRESHOLD}`));
