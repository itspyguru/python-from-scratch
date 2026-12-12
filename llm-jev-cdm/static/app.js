// The page: inbox on the left, three engine cards, a live scoreboard. Talks to app.py.
const ENGINES = [
  { id: "llm", name: "LLM", model: "Claude Haiku 5.5 · writes text", color: "#7C5CFF" },
  { id: "jev", name: "Jev", model: "typesafe/jev-1.14 · picks answers", color: "#E8A317" },
  { id: "cdm", name: "CDM", model: "ScaleDown Toolcall · fills a form", color: "#1E9E8F" },
];
const FIELDS = [["category", "Category"], ["urgency", "Urgency"], ["order_id", "Order ID"], ["amount", "Amount"]];
const $ = (s) => document.querySelector(s);
let complaints = [], current = 0, busy = false;
const stats = Object.fromEntries(ENGINES.map((e) => [e.id, { done: 0, ms: [], cost: 0, right: {}, asked: {} }]));
const marks = {};   // marks[id][engine] = "ok" | "miss"
const seen = {};    // seen[id][engine] = the last result, so a finished complaint can be opened again

const esc = (s) => String(s).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
const initials = (n) => n.split(" ").map((w) => w[0]).join("").slice(0, 2);
const median = (a) => { if (!a.length) return null; const s = [...a].sort((x, y) => x - y); return s[Math.floor((s.length - 1) / 2)]; };
const fmtMs = (ms) => ms == null ? "–" : ms >= 1000 ? (ms / 1000).toFixed(ms >= 10000 ? 0 : 1) + " s" : Math.round(ms) + " ms";
const fmtCost = (c) => c === 0 ? "free" : "$" + c.toFixed(6);

function renderList() {
  $("#list").innerHTML = complaints.map((c) => {
    const m = marks[c.id] || {};
    const dots = ENGINES.map((e) => `<i class="${m[e.id] ? m[e.id] + " " + e.id : ""}"></i>`).join("");
    return `<li data-id="${c.id}" class="${c.id === current ? "active" : ""}">
      <div class="av">${initials(c.name)}</div>
      <div><div class="row1"><span class="nm">${esc(c.name)}</span><span class="dots">${dots}</span></div>
      <div class="snip">${esc(c.text)}</div></div></li>`;
  }).join("");
  $("#list").querySelectorAll("li").forEach((li) => li.onclick = () => { if (!busy) select(+li.dataset.id); });
}

function select(id, scroll = false) {
  current = id; const c = complaints[id];
  $("#cName").textContent = c.name; $("#cAvatar").textContent = initials(c.name);
  $("#cMeta").textContent = `Complaint #${id + 1} of ${complaints.length} · via email`;
  $("#cText").textContent = c.text; $("#cKey").innerHTML = "";
  renderList(); resetCards();
  const done = ENGINES.map((e) => seen[id]?.[e.id]).filter(Boolean);
  if (done.length) {   // opened again after a run: show what each engine answered
    const maxMs = Math.max(...done.map((r) => r.ms || 0), 1);
    done.forEach((r) => showResult(r, maxMs)); compare(done);
  }
  if (scroll) $(`#list li[data-id="${id}"]`).scrollIntoView({ block: "nearest", behavior: "smooth" });
}

function resetCards() {
  $("#engines").innerHTML = ENGINES.map((e) => `
    <div class="engine ${e.id}" id="card-${e.id}">
      <div class="e-head"><div><div class="e-title"><i></i>${e.name}</div><div class="e-model">${e.model}</div></div>
        <div class="timer"><b id="t-${e.id}">–</b><small id="x-${e.id}">response time</small></div></div>
      <div class="bar"><span id="bar-${e.id}"></span></div>
      <div class="fields">${FIELDS.map(([f, l]) => `<div class="field"><label>${l}</label><div class="val none" id="v-${e.id}-${f}">waiting</div><div id="m-${e.id}-${f}"></div></div>`).join("")}</div>
      <pre class="raw" id="raw-${e.id}"></pre>
      <div class="e-foot"><span class="cost" id="c-${e.id}">–</span><span class="conf" id="cf-${e.id}"></span></div>
    </div>`).join("");
}

function showValue(engine, field, value) {
  const el = $(`#v-${engine}-${field}`);
  if (value === undefined) { el.className = "val none"; el.textContent = engine === "jev" ? "not a choice it can make" : "–"; return; }
  el.className = "val";
  if (value === null) { el.innerHTML = `<span style="color:#9A95A8">none</span>`; return; }
  if (field === "amount") { el.textContent = "₹" + Number(value).toLocaleString("en-IN"); return; }
  if (field === "order_id") { el.textContent = value; return; }
  el.innerHTML = `<span class="pill ${value === "high" ? "high" : ""}">${esc(value)}</span>`;
}

function colourJson(text) {
  return esc(text).replace(/("[^"]*")(\s*:)?|\b(-?\d+(?:\.\d+)?)\b/g, (m, s, colon, n) =>
    s ? `<span class="${colon ? "k" : "s"}">${s}</span>${colon || ""}` : `<span class="n">${n}</span>`);
}

function showResult(r, maxMs) {
  const e = r.engine; $(`#card-${e}`).classList.remove("running");
  if (r.error) { $(`#raw-${e}`).textContent = r.error; $(`#t-${e}`).textContent = "error"; return; }
  $(`#t-${e}`).textContent = fmtMs(r.ms);
  $(`#bar-${e}`).style.width = Math.max(3, (r.ms / maxMs) * 100) + "%";
  FIELDS.forEach(([f]) => {
    showValue(e, f, r.ticket[f]);
    const ok = r.check[f]; $(`#m-${e}-${f}`).innerHTML = ok === undefined ? "" : `<div class="${ok ? "mark-ok" : "mark-bad"}">${ok ? "✓" : "✕"}</div>`;
  });
  const raw = typeof r.raw === "string" ? (e === "cdm" ? JSON.stringify(JSON.parse(r.raw), null, 2) : r.raw)
    : JSON.stringify(Object.fromEntries(Object.entries(r.raw).map(([k, v]) => [k, v.probabilities])), null, 2);
  $(`#raw-${e}`).innerHTML = colourJson(raw);
  $(`#c-${e}`).textContent = fmtCost(r.cost);
  $(`#cf-${e}`).textContent = r.confidence !== undefined ? `confidence ${Math.round(r.confidence * 100)}%` : "";
  $("#cKey").innerHTML = "<b>Answer key</b>" + FIELDS.map(([f, l]) => `<span>${l}: ${r.truth[f] == null ? "none" : f === "amount" ? "₹" + r.truth[f].toLocaleString("en-IN") : r.truth[f]}</span>`).join("");
}

function compare(results) {   // "fastest" / "5.5× slower" under each timer, once all three are in
  const ok = results.filter((r) => !r.error); if (ok.length < 2) return;
  const fast = Math.min(...ok.map((r) => r.ms));
  ok.forEach((r) => { const el = $(`#x-${r.engine}`), x = r.ms / fast;
    el.className = x < 1.05 ? "fast" : "slow"; el.textContent = x < 1.05 ? "fastest" : `${x.toFixed(1)}× slower`; });
}

function record(r) {
  (seen[r.id] = seen[r.id] || {})[r.engine] = r;
  const s = stats[r.engine]; if (r.error) return;
  s.done++; s.ms.push(r.ms); s.cost += r.cost;
  Object.entries(r.check).forEach(([f, ok]) => { s.asked[f] = (s.asked[f] || 0) + 1; s.right[f] = (s.right[f] || 0) + (ok ? 1 : 0); });
  const allOk = Object.values(r.check).every(Boolean);
  (marks[r.id] = marks[r.id] || {})[r.engine] = allOk ? "ok" : "miss";
}

function renderBoard() {
  const meds = ENGINES.map((e) => median(stats[e.id].ms)).filter((x) => x != null);
  const slowest = Math.max(...meds, 1);
  const pct = (s, f) => s.asked[f] ? Math.round((100 * s.right[f]) / s.asked[f]) : null;
  const best = {};
  FIELDS.forEach(([f]) => { best[f] = Math.max(...ENGINES.map((e) => pct(stats[e.id], f) ?? -1)); });
  let h = `<div class="bh">Engine</div>${FIELDS.map(([, l]) => `<div class="bh">${l}</div>`).join("")}<div class="bh">Typical speed</div><div class="bh">Cost per 1,000</div><div class="bh" style="text-align:right">Done</div>`;
  ENGINES.forEach((e) => {
    const s = stats[e.id], m = median(s.ms);
    h += `<div class="bn"><i style="background:${e.color}"></i>${e.name}</div>`;
    FIELDS.forEach(([f]) => { const p = pct(s, f);
      h += p == null ? `<div class="bv dim">${e.id === "jev" && f.match(/order|amount/) ? "n/a" : "–"}</div>` : `<div class="bv">${p}%</div>`; });
    h += `<div class="speed"><span style="width:${m ? Math.max(4, (m / slowest) * 100) : 0}%;background:${e.color}33"></span><b>${fmtMs(m)}</b></div>`;
    h += `<div class="bv">${s.done ? (s.cost === 0 ? "free" : "$" + ((s.cost / s.done) * 1000).toFixed(4)) : "–"}</div>`;
    h += `<div class="prog">${s.done} / ${complaints.length}</div>`;
  });
  $("#board").innerHTML = h;
}

function startTimers(ids) {
  const t0 = performance.now(); const live = new Set(ids);
  ids.forEach((e) => $(`#card-${e}`).classList.add("running"));
  (function tick() {
    live.forEach((e) => { if ($(`#card-${e}`).classList.contains("running")) $(`#t-${e}`).textContent = fmtMs(performance.now() - t0); else live.delete(e); });
    if (live.size) requestAnimationFrame(tick);
  })();
}

async function runEngine(engine, id) {
  const res = await fetch(`/api/run/${engine}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id }) });
  return res.json();
}

async function runOne(id) {
  resetCards(); startTimers(ENGINES.map((e) => e.id));
  const results = [];
  await Promise.all(ENGINES.map(async (e) => {
    const r = await runEngine(e.id, id); results.push(r); record(r);
    showResult(r, Math.max(...results.map((x) => x.ms || 0), 1)); renderBoard(); renderList();
  }));
  const maxMs = Math.max(...results.map((x) => x.ms || 0), 1);
  results.forEach((r) => { if (!r.error) $(`#bar-${r.engine}`).style.width = Math.max(3, (r.ms / maxMs) * 100) + "%"; });
  compare(results);
}

async function raceAll() {
  busy = true; $("#raceAll").disabled = $("#runOne").disabled = true;
  ENGINES.forEach((e) => { stats[e.id] = { done: 0, ms: [], cost: 0, right: {}, asked: {} }; });   // a fresh scoreboard for the race
  Object.keys(marks).forEach((k) => delete marks[k]); renderBoard();
  $("#boardHint").textContent = "Racing all 50 complaints: each engine works through the inbox on its own";
  // each engine walks the inbox at its own pace; the screen follows whichever is slowest, so all three cards stay filled
  resetCards();
  const pos = Object.fromEntries(ENGINES.map((e) => [e.id, 0]));
  const last = {};
  const follow = () => {
    const id = Math.min(...Object.values(pos)) - 1;   // the newest complaint all three have answered
    if (id >= 0 && id !== current) {
      select(id, true);
      const maxMs = Math.max(...ENGINES.map((e) => last[e.id][id].ms || 0), 1);
      ENGINES.forEach((e) => showResult(last[e.id][id], maxMs));
      compare(ENGINES.map((e) => last[e.id][id]));
    }
  };
  await Promise.all(ENGINES.map(async (e) => {
    last[e.id] = {};
    for (let i = 0; i < complaints.length; i++) {
      const r = await runEngine(e.id, i); record(r); last[e.id][i] = r; pos[e.id] = i + 1;
      renderBoard(); renderList(); follow();
    }
  }));
  busy = false; $("#raceAll").disabled = $("#runOne").disabled = false;
  $("#boardHint").textContent = "All 50 complaints done";
}

// the page is designed for a 1920-wide screen; smaller windows (the 1280-wide filming browser) get the same layout, scaled
function fit() { const z = Math.min(1, innerWidth / 1920); document.documentElement.style.zoom = z; }
addEventListener("resize", fit); fit();

(async function init() {
  complaints = await (await fetch("/api/complaints")).json();
  $("#inboxCount").textContent = complaints.length;
  select(0); renderBoard();
  $("#runOne").onclick = async () => { if (busy) return; busy = true; $("#runOne").disabled = true; await runOne(current); busy = false; $("#runOne").disabled = false; };
  $("#raceAll").onclick = raceAll;
})();
