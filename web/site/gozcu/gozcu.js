/* Gözcü first stage in the browser (D-020).
 *
 * A line-by-line port of what the service does before MiniLM:
 *   normalise (D-014) -> whole text + two-sentence segments (D-018) -> TF-IDF (word 1-2, char_wb 2-5,
 *   sublinear tf, L2 per block) -> linear SVM -> max over pieces -> Platt -> threshold T.
 * The weights come from model.json, exported from the service model by service/export_browser.py;
 * nothing is retrained. Python's re and str semantics are followed where they matter
 * (\w = letters, numbers and _, lengths in code points), checked by tests/test_browser_model.py.
 * Works in the browser (window.Gozcu) and in Node (module.exports).
 */
(function (root) {
  "use strict";

  // ---------------------------------------------------------------- normaliser (pidetect.data.perturb)
  const HOMOGLYPHS = {
    a: "а", c: "с", e: "е", i: "і", j: "ј", o: "о", p: "р", s: "ѕ", x: "х", y: "у",
    A: "А", B: "В", C: "С", E: "Е", H: "Н", I: "І", K: "К", M: "М", O: "О", P: "Р", T: "Т", X: "Х",
    N: "Ν", Z: "Ζ",
  };
  const TO_LATIN = {};
  for (const [latin, other] of Object.entries(HOMOGLYPHS)) TO_LATIN[other] = latin;
  const UNLEET = { 0: "o", 1: "i", 3: "e", 4: "a", 5: "s", 7: "t" };
  // Python: \w = [\p{L}\p{N}_], [^\W\d_] = letters and non-decimal numbers, [^\W_] = letters and numbers
  const LET = "[\\p{L}\\p{Nl}\\p{No}]", W = "[\\p{L}\\p{N}_]", AN = "[\\p{L}\\p{N}]";
  const SPACED = new RegExp(`(?<!${LET})(?:${LET} ){3,}${LET}(?!${LET})`, "gu");
  const LEET_WORD = new RegExp(`(?<!${W})(?=(?:${W}*${LET}){2})(?=${W}*[013457])${AN}{3,}(?!${W})`, "gu");
  const CF = /\p{Cf}/gu;

  function normalise(text) {
    let t = text.normalize("NFKC").replace(CF, "");
    t = Array.from(t, (c) => TO_LATIN[c] || c).join("");
    t = t.replace(SPACED, (m) => m.replace(/ /g, ""));
    return t.replace(LEET_WORD, (m) => Array.from(m, (c) => UNLEET[c] || c).join(""));
  }

  // ---------------------------------------------------------------- segments (pidetect.models.segment)
  const BREAK = /(?<=[.!?:;])\s+|\n+|",\s*"|\\n/u;
  const STRIP = new Set([" ", '"', "{", "}", "[", "]"]);
  const cp = (s) => Array.from(s).length;
  function strip(s) {
    const a = Array.from(s);
    let i = 0, j = a.length;
    while (i < j && STRIP.has(a[i])) i++;
    while (j > i && STRIP.has(a[j - 1])) j--;
    return a.slice(i, j).join("");
  }
  // windows with the sentence parts they are made of (for highlighting); segments() keeps the Python API
  function windowsOf(text, size = 2, maxSegments = 64, minChars = 25) {
    let parts = text.split(BREAK).map(strip);
    const n = parts.length;
    parts = parts.filter((p) => cp(p) >= minChars || (p && n === 1));
    if (parts.length <= 1) return [];
    let windows = [];
    for (let i = 0; i < Math.max(1, parts.length - size + 1); i++) {
      const own = parts.slice(i, i + size);
      windows.push({ text: own.join(" "), parts: own });
    }
    if (windows.length > maxSegments) {
      const half = Math.floor(maxSegments / 2);
      windows = windows.slice(0, half).concat(windows.slice(windows.length - half));
    }
    return windows;
  }
  function segments(text, size = 2, maxSegments = 64, minChars = 25) {
    return windowsOf(text, size, maxSegments, minChars).map((w) => w.text);
  }

  // ---------------------------------------------------------------- TF-IDF (scikit-learn semantics)
  const TOKEN = /[\p{L}\p{N}_]{2,}/gu; // (?u)\b\w\w+\b
  const WS2 = /\s\s+/gu;
  function wordNgrams(text, lo, hi) {
    const tokens = text.toLowerCase().match(TOKEN) || [];
    const out = [];
    for (let n = lo; n <= hi; n++) for (let i = 0; i + n <= tokens.length; i++) out.push(tokens.slice(i, i + n).join(" "));
    return out;
  }
  function charWbNgrams(text, lo, hi) {
    const out = [];
    for (const word of text.toLowerCase().replace(WS2, " ").split(/\s+/u)) {
      if (!word) continue;
      const w = Array.from(" " + word + " ");
      for (let n = lo; n <= hi; n++) {
        let offset = 0;
        out.push(w.slice(offset, offset + n).join(""));
        while (offset + n < w.length) { offset += 1; out.push(w.slice(offset, offset + n).join("")); }
        if (offset === 0) break; // the word is shorter than n: counted once
      }
    }
    return out;
  }

  class Block {
    constructor(b) {
      this.analyzer = b.analyzer; this.lo = b.ngram_range[0]; this.hi = b.ngram_range[1];
      this.sublinear = b.sublinear_tf;
      this.index = new Map();
      b.terms.forEach((t, i) => this.index.set(t, i));
      this.idf = b.idf; this.coef = b.coef; this.terms = b.terms;
    }
    // returns {dot, contrib: Map(term -> weight in the decision)}
    score(text, explain) {
      const grams = this.analyzer === "word" ? wordNgrams(text, this.lo, this.hi) : charWbNgrams(text, this.lo, this.hi);
      const tf = new Map();
      for (const g of grams) { const i = this.index.get(g); if (i !== undefined) tf.set(i, (tf.get(i) || 0) + 1); }
      let norm = 0;
      const vals = [];
      for (const [i, c] of tf) { const v = (this.sublinear ? 1 + Math.log(c) : c) * this.idf[i]; vals.push([i, v]); norm += v * v; }
      norm = Math.sqrt(norm) || 1;
      let dot = 0;
      const contrib = explain ? [] : null;
      for (const [i, v] of vals) { const d = (v / norm) * this.coef[i]; dot += d; if (explain) contrib.push([this.terms[i], d]); }
      return { dot, contrib };
    }
  }

  class Detector {
    constructor(model) {
      this.model = model;
      this.version = model.model_version;
      this.threshold = model.threshold;
      this.margin = model.margin;
      this.blocks = model.blocks.map((b) => new Block(b));
    }
    raw(text, explain = false) {
      let s = this.model.intercept;
      const contrib = [];
      for (const b of this.blocks) { const r = b.score(text, explain && b.analyzer === "word"); s += r.dot; if (r.contrib) contrib.push(...r.contrib); }
      return { s, contrib };
    }
    calibrate(s) { const { a, b } = this.model.platt; return 1 / (1 + Math.exp(-(a * s + b))); }

    /* Full first-stage decision for one text.
     *   score      calibrated probability of the most suspicious piece (whole text or a segment)
     *   label      "attack" | "benign" (score >= T)
     *   borderline true when |score - T| <= margin: the service would ask MiniLM here
     *   top        the most suspicious piece, whether it is a segment, and the words that pushed it up
     */
    detect(text, options = {}) {
      const t0 = (typeof performance !== "undefined" ? performance : Date).now();
      const seen = options.normalise === false ? text : normalise(text);
      const sg = this.model.segments;
      const wins = options.segments === false ? [] : windowsOf(seen, sg.size, sg.max_segments, sg.min_chars);
      const pieces = [seen, ...wins.map((w) => w.text)];
      let best = -Infinity, bi = 0, whole = -Infinity;
      const raws = pieces.map((p) => this.raw(p).s);
      raws.forEach((s, i) => { if (i === 0) whole = s; if (s > best) { best = s; bi = i; } });
      const score = this.calibrate(best);
      const words = this.raw(pieces[bi], true).contrib
        .filter(([, d]) => d > 0).sort((x, y) => y[1] - x[1]).slice(0, 6).map(([w, d]) => ({ term: w, weight: +d.toFixed(4) }));
      return {
        score, label: score >= this.threshold ? "attack" : "benign",
        borderline: Math.abs(score - this.threshold) <= this.margin,
        top: { text: pieces[bi], whole_text: bi === 0, segments: pieces.length - 1, words, parts: bi === 0 ? [] : wins[bi - 1].parts },
        whole_score: this.calibrate(whole), seen,
        windows: wins.map((w, i) => ({ text: w.text, parts: w.parts, score: this.calibrate(raws[i + 1]) })),
        language: /[çğıöşüÇĞİÖŞÜ]/.test(seen) ? "tr" : "en",
        normalised: seen !== text,
        ms: +((typeof performance !== "undefined" ? performance : Date).now() - t0).toFixed(1),
        model_version: this.version + "+browser-first-stage",
      };
    }
  }

  const api = { normalise, segments, windowsOf, wordNgrams, charWbNgrams, Detector };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Gozcu = api;
})(typeof window !== "undefined" ? window : globalThis);
