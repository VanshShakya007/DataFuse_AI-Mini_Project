/* DataFuse AI - frontend logic (plain JavaScript).
   Pattern used everywhere: read the form -> fetch() the Flask API -> draw the result. */

const state = { loaded: false, columns: null, active: "upload" };
const $ = (id) => document.getElementById(id);

const TITLES = {
  upload: "Dashboard and Upload", profiling: "Data Profiling", eda: "Exploratory Analysis",
  preprocessing: "Preprocessing", features: "Feature Engineering",
  ml: "ML Recommendations", download: "Download and Export",
};

/* ---------------------------------------------------------- helpers */
function esc(value) {
  return String(value).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function fmt(value) {                       // format one table cell
  if (value === null || value === undefined) return '<span class="null">null</span>';
  if (typeof value === "number") return Number.isInteger(value) ? String(value) : String(Number(value.toFixed(4)));
  return esc(value);
}

function num(value) {                       // format a statistic
  if (value === null || value === undefined) return '<span class="null">-</span>';
  return String(Number(Number(value).toFixed(4)));
}

function table(headers, rows, cssClass = "") {
  if (!rows.length) return '<p class="muted">Nothing to show.</p>';
  const isNum = (c) => /^-?\d+(\.\d+)?(e[+-]?\d+)?%?$/i.test(String(c));   // numbers are right-aligned
  const head = headers.map((h, i) => `<th${isNum(rows[0][i]) ? ' class="num"' : ""}>${esc(h)}</th>`).join("");
  const body = rows.map((r) => `<tr>${r.map((c) => `<td${isNum(c) ? ' class="num"' : ""}>${c}</td>`).join("")}</tr>`).join("");
  return `<div class="table-wrap"><table class="${cssClass}"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}

function summaryTable(pairs) {              // pairs: [label, value, highlight?]
  return `<table class="kv"><tbody>` + pairs.map(([label, value, warn]) =>
    `<tr><th>${esc(label)}</th><td class="${warn ? "warn" : ""}">${esc(value)}</td></tr>`).join("") + "</tbody></table>";
}

function showAlert(message, type = "error") {
  $("alertBox").innerHTML = `<div class="alert ${type}"><span>${esc(message)}</span>` +
    `<button aria-label="Close" onclick="this.parentElement.remove()">&times;</button></div>`;
  if (type !== "error") setTimeout(() => { $("alertBox").innerHTML = ""; }, 7000);
  window.scrollTo(0, 0);
}

async function api(url, options = {}) {
  const response = await fetch(url, options);
  let data = null;
  try { data = await response.json(); } catch (e) { /* not JSON */ }
  if (!response.ok) throw new Error((data && data.error) || `Request failed (${response.status})`);
  return data;
}

function postJSON(url, body) {
  return api(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
}

function version() { return $("versionSelect").value; }

async function withButton(buttonId, busyText, task) {   // disable a button while a request runs
  const button = $(buttonId);
  const original = button.textContent;
  button.disabled = true;
  button.textContent = busyText;
  try { await task(); }
  catch (error) { showAlert(error.message); }
  finally { button.disabled = false; button.textContent = original; }
}

function fillSelect(id, columns, blankLabel = null) {
  const select = $(id);
  const previous = select.value;
  let html = blankLabel ? `<option value="">${esc(blankLabel)}</option>` : "";
  html += columns.map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join("");
  select.innerHTML = html;
  if (columns.includes(previous)) select.value = previous;
}

function renderCheckList(id, columns, checked, emptyText) {
  $(id).innerHTML = columns.length
    ? columns.map((c) => `<label class="check"><input type="checkbox" value="${esc(c)}" ${checked ? "checked" : ""}> ${esc(c)}</label>`).join("")
    : `<span class="muted">${esc(emptyText)}</span>`;
}

function checkedValues(id) {
  return Array.from($(id).querySelectorAll("input:checked")).map((i) => i.value);
}

/* -------------------------------------------------------- navigation */
function showSection(name) {
  if (name !== "upload" && !state.loaded) {
    showAlert("Please upload a dataset first.");
    name = "upload";
  }
  state.active = name;
  if (name !== "upload") $("alertBox").innerHTML = "";
  document.querySelectorAll(".section").forEach((s) => s.classList.toggle("active", s.id === "section-" + name));
  document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.section === name));
  $("pageTitle").textContent = TITLES[name];
  if (state.loaded) loadSection(name);
}

function loadSection(name) {
  if (name === "profiling") loadProfile();
  if (name === "features") loadFeatureInfo();
  if (name === "download") loadDownloadInfo();
}

/* ---------------------------------------------- status, preview, columns */
async function refreshStatus() {
  const s = await api("/api/status");
  state.loaded = s.loaded;
  $("datasetInfo").hidden = !s.loaded;
  if (!s.loaded) { $("sidebarFile").textContent = "No dataset loaded"; return null; }
  $("sidebarFile").textContent = `${s.filename} (${s.processed_rows} x ${s.processed_cols})`;
  const fileFormat = "." + s.extension + (s.sheet ? ` (sheet: ${s.sheet})` : "");
  $("infoCards").innerHTML = summaryTable([
    ["File name", s.filename], ["File format", fileFormat],
    ["Rows", `${s.processed_rows} (original: ${s.original_rows})`],
    ["Columns", `${s.processed_cols} (original: ${s.original_cols})`]]);
  return s;
}

async function loadPreview() {
  const data = await api(`/api/preview?version=${version()}&rows=${$("previewRows").value}`);
  $("previewTable").innerHTML = table(data.columns, data.rows.map((r) => r.map(fmt)));
}

async function loadColumns() {
  const c = await api(`/api/columns?version=${version()}`);
  state.columns = c;
  updateChartFields();
  fillSelect("featA", c.numeric); fillSelect("featB", c.numeric);
  fillSelect("mlTarget", c.all);
  renderCheckList("encodeList", c.categorical, false, "No categorical columns.");
  renderCheckList("scaleList", c.numeric, true, "No numerical columns.");
}

async function afterDataChange() {          // call after upload / preprocessing / reset
  await refreshStatus();
  if (!state.loaded) return;
  await loadColumns();
  await loadPreview();
  loadSection(state.active);
}

/* ----------------------------------------------------------- upload */
async function uploadFile(sheet) {
  const file = $("fileInput").files[0];
  if (!file) { showAlert("Please choose a file first."); return; }
  const form = new FormData();
  form.append("file", file);
  if (sheet) form.append("sheet", sheet);
  const data = await api("/api/upload", { method: "POST", body: form });
  if (data.needs_sheet) {
    fillSelect("sheetSelect", data.sheets);
    $("sheetRow").hidden = false;
    showAlert("This Excel file has several worksheets. Choose one and click 'Load worksheet'.", "info");
    return;
  }
  $("sheetRow").hidden = true;
  $("versionSelect").value = "processed";
  showAlert(`Loaded ${data.filename}: ${data.rows} rows and ${data.cols} columns.`, "success");
  await afterDataChange();
}

/* -------------------------------------------------------- profiling */
async function loadProfile() {
  const p = await api(`/api/profile?version=${version()}`);
  $("profileCards").innerHTML = summaryTable([
    ["Total rows", p.rows], ["Total columns", p.columns],
    ["Numerical columns", p.numeric_count], ["Categorical columns", p.categorical_count],
    ["Date columns", p.date_count],
    ["Missing cells", `${p.missing_cells} (${p.missing_cells_pct}% of all cells)`, p.missing_cells > 0],
    ["Duplicate rows", p.duplicate_rows, p.duplicate_rows > 0],
    ["Constant columns", p.constant_columns.length ? `${p.constant_columns.length} (${p.constant_columns.join(", ")})` : "0",
      p.constant_columns.length > 0]]);

  $("colTable").innerHTML = table(
    ["Column", "Type", "Data type", "Missing", "Missing %", "Unique values", "Constant"],
    p.columns_info.map((c) => [esc(c.column), esc(c.kind), esc(c.dtype), c.missing, c.missing_pct + "%", c.unique,
      c.constant ? '<span class="tag bad">Yes</span>' : "No"]));
  $("numTable").innerHTML = p.numeric_stats.length
    ? table(["Column", "Mean", "Median", "Minimum", "Maximum", "Std. deviation"],
        p.numeric_stats.map((s) => [esc(s.column), num(s.mean), num(s.median), num(s.min), num(s.max), num(s.std)]))
    : '<p class="muted">This dataset has no numerical columns.</p>';
  $("catTable").innerHTML = p.categorical_stats.length
    ? table(["Column", "Unique values", "Most frequent value", "Its count"],
        p.categorical_stats.map((s) => [esc(s.column), s.unique, s.top === null ? fmt(null) : esc(s.top), s.top_count]))
    : '<p class="muted">This dataset has no categorical columns.</p>';
}

/* -------------------------------------------------------------- EDA */
const CHART_SETUP = {            // which fields each chart needs: [label, column kind, optional?]
  histogram: { x: ["Numerical column", "numeric", false], bins: true },
  bar:       { x: ["Category column", "all", false], y: ["Value column (optional, shows the average)", "numeric", true] },
  box:       { y: ["Numerical column", "numeric", false], x: ["Group by (optional)", "categorical", true] },
  scatter:   { x: ["X axis", "numeric", false], y: ["Y axis", "numeric", false], color: ["Color by (optional)", "all", true] },
  heatmap:   {},
};

function updateChartFields() {
  if (!state.columns) return;
  const setup = CHART_SETUP[$("chartType").value];
  document.querySelectorAll("[data-field]").forEach((el) => { el.hidden = !(el.dataset.field in setup); });
  const labelIds = { x: "labelX", y: "labelY", color: "labelColor" };
  const selectIds = { x: "chartX", y: "chartY", color: "chartColor" };
  for (const field of ["x", "y", "color"]) {
    if (!(field in setup)) continue;
    const [label, kind, optional] = setup[field];
    $(labelIds[field]).textContent = label;
    fillSelect(selectIds[field], state.columns[kind], optional ? "(none)" : null);
  }
}

async function generateChart() {
  const body = { version: version(), chart_type: $("chartType").value, x: $("chartX").value,
                 y: $("chartY").value, color: $("chartColor").value, bins: $("chartBins").value };
  const figure = await postJSON("/api/chart", body);
  $("chartArea").innerHTML = "";
  Plotly.newPlot("chartArea", figure.data, figure.layout, { responsive: true, displaylogo: false });
}

/* ---------------------------------------------------- preprocessing */
async function detectOutliers() {
  const data = await api(`/api/outliers?version=${version()}`);
  $("outlierCard").hidden = false;
  $("outlierResult").innerHTML = data.outliers.length
    ? table(["Column", "Lower limit", "Upper limit", "Outliers", "% of rows"],
        data.outliers.map((o) => [esc(o.column), num(o.lower), num(o.upper), o.outliers, o.percent + "%"]))
    : '<p class="muted">No numerical columns to check.</p>';
}

async function applyPreprocessing() {
  const options = {
    remove_duplicates: $("opDup").checked,
    numeric_missing: $("opNumMissing").value, categorical_missing: $("opCatMissing").value,
    outlier_mode: $("opOutlier").value,
    encode_columns: checkedValues("encodeList"), drop_first: $("opDropFirst").checked,
    scaling: $("opScaling").value, scale_columns: checkedValues("scaleList"),
  };
  const result = await postJSON("/api/preprocess", options);
  $("versionSelect").value = "processed";
  $("preprocessResult").innerHTML =
    `<div class="alert success"><div><strong>Done. The processed copy now has ${result.rows} rows and ${result.cols} columns.</strong>` +
    `<ul class="plain">${result.messages.map((m) => `<li>${esc(m)}</li>`).join("")}</ul></div></div>`;
  await afterDataChange();
}

async function resetData() {
  const result = await api("/api/reset", { method: "POST" });
  $("preprocessResult").innerHTML = `<div class="alert info">${esc(result.message)}</div>`;
  await afterDataChange();
}

/* ------------------------------------------------ feature engineering */
async function loadFeatureInfo() {
  const threshold = $("corrThreshold").value || 0.9;
  const info = await api(`/api/feature-info?version=${version()}&threshold=${threshold}`);
  renderCheckList("dateList", info.date_columns, true, "No date columns were detected.");
  $("dateInfo").innerHTML = info.date_columns.length ? '<p class="muted">Detected date columns:</p>' : "";
  $("constantInfo").innerHTML = info.constant_columns.length
    ? `<p>Found ${info.constant_columns.length} constant column(s): <strong>${info.constant_columns.map(esc).join(", ")}</strong></p>`
    : '<p class="muted">No constant columns found.</p>';
  $("btnDropConstant").hidden = !info.constant_columns.length;
  $("corrInfo").innerHTML = info.correlated_pairs.length
    ? table(["Column A", "Column B", "|Correlation|"], info.correlated_pairs.map((p) => [esc(p.column_a), esc(p.column_b), p.correlation]))
    : '<p class="muted">No highly correlated pairs for this threshold.</p>';
}

async function runFeature(body) {
  const result = await postJSON("/api/features", body);
  $("versionSelect").value = "processed";
  showAlert(result.message, "success");
  await afterDataChange();
}

function updateFeatureForm() {
  $("featBWrap").hidden = ["square", "log1p"].includes($("featOp").value);
}

/* ------------------------------------------------- ML recommendations */
async function runMl() {
  const target = $("mlTarget").value;
  const r = await postJSON("/api/ml", { version: version(), target: target });
  const fitClass = { "Recommended": "good", "Good option": "", "Use with caution": "caution" };
  let html = `<div class="card"><h2>Problem type: ${r.problem_type === "classification" ? "Classification" : "Regression"}</h2>` +
    `<p>${esc(r.reason)}</p><p class="muted">Rows with a target value: ${r.rows_used}. Feature columns: ${r.features}.</p></div>`;
  if (r.warnings.length) {
    html += `<div class="card"><h2>Data readiness</h2><ul class="plain">${r.warnings.map((w) => `<li>${esc(w)}</li>`).join("")}</ul></div>`;
  }
  html += `<div class="card"><h2>Recommended algorithms</h2>` + table(
    ["Algorithm", "Suitability", "Why it may suit this data", "Keep in mind"],
    r.recommendations.map((a) => [`<strong>${esc(a.algorithm)}</strong>`,
      `<span class="tag ${fitClass[a.fit]}">${esc(a.fit)}</span>`, esc(a.why), esc(a.note)]), "wrap-text") + "</div>";
  $("mlResult").innerHTML = html;
}

/* ---------------------------------------------------------- download */
async function loadDownloadInfo() {
  const s = await api("/api/status");
  $("downloadSummary").textContent =
    `Downloads contain the processed dataset: ${s.processed_rows} rows and ${s.processed_cols} columns (original: ${s.original_rows} x ${s.original_cols}).`;
  $("historyList").innerHTML = s.history.length
    ? `<ul class="plain">${s.history.map((m) => `<li>${esc(m)}</li>`).join("")}</ul>`
    : '<p class="muted">No operations applied yet. The downloads will contain the original data.</p>';
}

/* ------------------------------------------------------ event wiring */
document.querySelectorAll(".nav-item").forEach((b) => b.addEventListener("click", () => showSection(b.dataset.section)));

$("btnUpload").addEventListener("click", () => withButton("btnUpload", "Uploading...", () => uploadFile(null)));
$("btnSheet").addEventListener("click", () => withButton("btnSheet", "Loading...", () => uploadFile($("sheetSelect").value)));
$("fileInput").addEventListener("change", () => { $("sheetRow").hidden = true; });
$("previewRows").addEventListener("change", () => loadPreview().catch((e) => showAlert(e.message)));

$("versionSelect").addEventListener("change", () => {
  if (!state.loaded) return;
  loadColumns().then(loadPreview).then(() => loadSection(state.active)).catch((e) => showAlert(e.message));
});

$("chartType").addEventListener("change", updateChartFields);
$("btnChart").addEventListener("click", () => withButton("btnChart", "Generating...", generateChart));

$("btnOutliers").addEventListener("click", () => withButton("btnOutliers", "Checking...", detectOutliers));
$("btnApply").addEventListener("click", () => withButton("btnApply", "Applying...", applyPreprocessing));
$("btnReset").addEventListener("click", () => withButton("btnReset", "Resetting...", resetData));
document.querySelectorAll(".mini-actions .link").forEach((b) => b.addEventListener("click", () => {
  $(b.dataset.target).querySelectorAll("input").forEach((i) => { i.checked = b.dataset.check === "1"; });
}));

$("btnDates").addEventListener("click", () => withButton("btnDates", "Creating...", () => runFeature({
  action: "dates", columns: checkedValues("dateList"),
  parts: Array.from(document.querySelectorAll(".datePart:checked")).map((i) => i.value) })));
$("featOp").addEventListener("change", updateFeatureForm);
$("btnFeature").addEventListener("click", () => withButton("btnFeature", "Creating...", () => runFeature({
  action: "new_feature", column_a: $("featA").value, operation: $("featOp").value,
  column_b: $("featB").value, new_name: $("featName").value })));
$("btnDropConstant").addEventListener("click", () => withButton("btnDropConstant", "Dropping...", () => runFeature({ action: "drop_constant" })));
$("btnFindCorr").addEventListener("click", () => withButton("btnFindCorr", "Searching...", loadFeatureInfo));
$("btnDropCorr").addEventListener("click", () => withButton("btnDropCorr", "Dropping...", () => runFeature({
  action: "drop_correlated", threshold: $("corrThreshold").value })));

$("btnMl").addEventListener("click", () => withButton("btnMl", "Analysing...", runMl));

document.querySelectorAll("[data-download]").forEach((a) => a.addEventListener("click", (event) => {
  if (!state.loaded) { event.preventDefault(); showAlert("Please upload a dataset first."); }
}));

updateFeatureForm();
afterDataChange().catch(() => {});          // if the server still holds a dataset (page refresh), show it again