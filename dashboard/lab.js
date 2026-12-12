"use strict";

const byId = id => document.getElementById(id);
const samples = {
  hi: byId("copy").defaultValue,
  bn: "আপনার নিবন্ধন নম্বর লিখুন",
  gu: "તમારો નોંધણી નંબર દાખલ કરો",
  ta: "உங்கள் பதிவு எண்ணை உள்ளிடவும்",
  te: "మీ నమోదు సంఖ్యను నమోదు చేయండి"
};

function measure() {
  if (byId("lab").hidden) return;
  const box = byId("box");
  const copy = byId("copy");
  box.lang = copy.lang = byId("sample").value;
  box.textContent = copy.value;
  for (const [id, prop] of [["width", "width"], ["size", "fontSize"], ["leading", "lineHeight"]]) {
    const value = byId(id).value + (id === "leading" ? "" : "px");
    document.querySelector('output[for="' + id + '"]').value = value;
    box.style[prop] = value;
  }
  box.style.whiteSpace = byId("wrap").checked ? "pre-wrap" : "pre";
  const range = document.createRange();
  range.selectNodeContents(box);
  const rects = Array.from(range.getClientRects());
  byId("lines").textContent = new Set(rects.map(r => r.top)).size;
  const x = box.scrollWidth - box.clientWidth;
  const y = box.scrollHeight - box.clientHeight;
  byId("overX").textContent = x + " px";
  byId("overY").textContent = y + " px";
  const status = byId("status");
  status.textContent = !copy.value ? "Enter text to test" :
    x || y ? "Layout overflow detected" : "No layout overflow";
  for (const node of [box, status]) node.classList.toggle("issue", Boolean(x || y));
  byId("points").textContent = Array.from(copy.value, ch =>
    "U+" + ch.codePointAt(0).toString(16).toUpperCase().padStart(4, "0")).join(" ");
}

byId("controls").addEventListener("input", event => {
  if (event.target.id === "sample") byId("copy").value = samples[event.target.value];
  measure();
});
byId("controls").addEventListener("reset", () => requestAnimationFrame(measure));
window.addEventListener("resize", measure);
function route() {
  const active = location.hash === "#reports" ? "reports" : "lab";
  for (const link of document.querySelectorAll("nav a")) {
    const panel = byId(link.hash.slice(1));
    panel.hidden = panel.id !== active;
    if (panel.hidden) link.removeAttribute("aria-current");
    else link.setAttribute("aria-current", "page");
  }
  measure();
}
window.addEventListener("hashchange", route);
route();

// Build searchable plain text once. Never follow URLs or render markup from a report.
function finding(row, status) {
  const title = status + " · " + row.id;
  const info = [row.component, row.selector, row.browser, row.feature];
  if (Number.isFinite(row.width)) info.push(row.width + " px");
  if (Number.isFinite(row.changed_pixels)) info.push(row.changed_pixels + " changed pixels");
  const lines = [info.filter(Boolean).join(" · "), row.text];
  for (const d of row.diagnostics ?? []) {
    if (typeof d.code !== "string") throw Error();
    lines.push([d.severity, d.code, d.message, d.confidence].filter(Boolean).join(" · "),
      typeof d.evidence === "object" ? JSON.stringify(d.evidence) : d.evidence, d.suggestion);
  }
  const body = lines.filter(Boolean).join("\n");
  return {status, title, body, search: (title + " " + body).toLowerCase()};
}

let findings = [];
let results = [];
let shown = 0;
function nextPage() {
  for (const row of results.slice(shown, shown + 25)) {
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = row.title;
    summary.className = row.status.toLowerCase();
    const p = document.createElement("p");
    p.textContent = row.body;
    details.append(summary, p);
    byId("rows").append(details);
    shown++;
  }
  byId("more").hidden = shown === results.length;
  byId("count").textContent = shown + " of " + results.length + " matching findings";
}
function filter() {
  const query = byId("query").value.toLowerCase().trim();
  const status = byId("filter").value;
  results = findings.filter(row => (!status || row.status === status) && row.search.includes(query));
  shown = 0;
  byId("rows").replaceChildren();
  nextPage();
}
byId("query").addEventListener("input", filter);
byId("filter").addEventListener("change", filter);
byId("more").addEventListener("click", nextPage);

function validateResults(total, passed, failures, warnings) {
  if (!Number.isSafeInteger(total) || total < 0 ||
      !Array.isArray(failures) || !Array.isArray(warnings)) throw Error();
  // The original v0 reports omit passing IDs and list failures only.
  const successes = total - failures.length - warnings.length;
  if (successes < 0 || (passed !== undefined &&
      (!Array.isArray(passed) || passed.length !== successes))) throw Error();

  const ids = new Set();
  function register(id) {
    if (typeof id !== "string" || !/^[A-Za-z0-9_.-]+$/.test(id) || ids.has(id)) throw Error();
    ids.add(id);
  }
  for (const id of passed ?? []) register(id);
  for (const row of failures) register(row.id);
  for (const row of warnings) register(row.id);
  return successes;
}

let generation = 0;
byId("file").addEventListener("change", async event => {
  const request = ++generation;
  const file = event.target.files[0];
  const message = byId("message");
  byId("review").hidden = true;
  findings = [];
  filter();
  message.textContent = "";
  if (!file) return;
  if (file.size > 10 * 1024 * 1024) {
    message.textContent = "This file exceeds 10 MiB.";
    return;
  }
  try {
    const source = await file.text();
    if (request !== generation) return;
    const {total, failures, warnings = [], passed, error} = JSON.parse(source);
    if (error) {
      message.textContent = "Run error · " + String(error);
      return;
    }
    const successes = validateResults(total, passed, failures, warnings);
    findings = failures.map(row => finding(row, "Failure"))
      .concat(warnings.map(row => finding(row, "Warning")));
    byId("passed").textContent = successes;
    byId("warnings").textContent = warnings.length;
    byId("failures").textContent = failures.length;
    byId("query").value = byId("filter").value = "";
    filter();
    message.textContent = file.name + " · " + total + " checks";
    byId("review").hidden = false;
  } catch {
    if (request === generation) message.textContent = "Invalid Akshar CI JSON report.";
  }
});
