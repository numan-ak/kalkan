/**
 * Kalkan online study: receives one finished session and appends it to this spreadsheet.
 *
 * Setup (once, about five minutes):
 *   1. Create a Google Sheet. Extensions > Apps Script, replace the code with this file and save.
 *   2. Deploy > New deployment > type "Web app".
 *        Execute as: Me          Who has access: Anyone
 *      Authorise when asked. Copy the web app URL (ends with /exec).
 *   3. Put the URL into web/study/config.js as `endpoint` and publish the page.
 *   4. Test: open the page, finish a session, and check that a row appears in the "responses" sheet.
 *      Delete test rows before the real study starts (or write "test" in the "note" column).
 *
 * Nothing identifying is collected: no name, e-mail or IP address (Apps Script does not expose the
 * sender's IP). Each row holds summary columns for a quick look and the full session as JSON in the
 * last column, which the analysis reads (download the sheet as CSV into docs/usability/ and run
 * python scripts/usability_report.py).
 */

const SHEET = "responses";
const SPREADSHEET_ID = ""; // empty: the spreadsheet this script is bound to
const TASKS = ["G1", "G2", "G3", "G4", "G5", "G6"];
const HEADER = [
  "received_at", "participant", "version", "mode", "started_at", "finished_at", "total_seconds",
  "role", "llm", "admin", "security", "tasks_correct", "task_seconds",
  ...TASKS.map((t) => t + "_ok"), ...TASKS.map((t) => t + "_seq"),
  "sus_score", "ueq_pragmatic", "ueq_hedonic", "ueq_overall", "trust_score", "attention_passed", "enough_info", "note", "json",
];
const MAX_BYTES = 45000; // one cell holds at most 50 000 characters

function doPost(e) {
  const lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try {
    const raw = (e && e.postData && e.postData.contents) || "";
    if (raw.length > MAX_BYTES) return reply({ ok: false, error: "too large" });
    const r = JSON.parse(raw);
    if (r.study !== "kalkan-usability" || !/^K-[A-Z0-9]{4}$/.test(r.participant || "")) return reply({ ok: false, error: "not a study record" });
    const sheet = target();
    const known = sheet.getRange(2, 2, Math.max(sheet.getLastRow() - 1, 1), 1).getValues().flat();
    const note = known.indexOf(r.participant) >= 0 ? "duplicate" : "";
    const P = r.profile || {}, U = r.ueq_scores || {}, T = r.tasks || [];
    const by = (id) => T.find((t) => t.id === id) || {};
    sheet.appendRow([
      new Date(), r.participant, r.version, r.mode, r.started_at, r.finished_at, r.total_seconds,
      P.role, P.llm, P.admin, P.security, T.filter((t) => t.correct).length, T.reduce((s, t) => s + (t.seconds || 0), 0),
      ...TASKS.map((id) => (by(id).correct === undefined ? "" : by(id).correct)), ...TASKS.map((id) => by(id).seq || ""),
      r.sus_score, U.pragmatic, U.hedonic, U.overall, r.trust_score, r.attention ? r.attention.passed : "",
      (r.open || {}).enough_info || "", note, raw,
    ]);
    return reply({ ok: true, participant: r.participant });
  } catch (err) {
    return reply({ ok: false, error: String(err) });
  } finally {
    lock.releaseLock();
  }
}

function doGet() {
  return reply({ ok: true, service: "kalkan-study", rows: Math.max(target().getLastRow() - 1, 0) });
}

function target() {
  const book = SPREADSHEET_ID ? SpreadsheetApp.openById(SPREADSHEET_ID) : SpreadsheetApp.getActiveSpreadsheet();
  let sheet = book.getSheetByName(SHEET);
  if (!sheet) {
    sheet = book.insertSheet(SHEET);
    sheet.appendRow(HEADER);
    sheet.setFrozenRows(1);
    sheet.getRange(1, 1, 1, HEADER.length).setFontWeight("bold");
  }
  return sheet;
}

function reply(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
