// Sticker Studio: page helpers (chips, grid, sheets, toast). The Telegram + server logic is in app.js.
const $ = (id) => document.getElementById(id);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const state = { style: "cartoon", scene: null, stickers: [], selecting: false, selected: new Set(), open: null, busy: false, current: null, thumbUrl: null };

function toast(text) {
  const t = $("toast");
  t.textContent = text;
  t.classList.add("on");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.classList.remove("on"), 6000);   // long enough to read an error
}

function showStep(i) {
  document.querySelectorAll(".steps li").forEach((li) => {
    const n = Number(li.dataset.step);
    li.className = n < i ? "done" : n === i ? "now" : "";
  });
}

function showResult(sticker) {
  return new Promise((done) => {
    const img = $("result");
    img.onload = img.onerror = () => {
      $("stage").dataset.state = "done";
      $("meta").textContent = `512 × 512 · cut out · $${(sticker.cost || 0).toFixed(3)}`;
      $("again").hidden = false;
      done();
    };
    img.src = sticker.png;
  });
}

function renderGrid(newFirst = false) {
  $("collection").hidden = state.stickers.length === 0;
  $("count").textContent = state.stickers.length;
  $("grid").innerHTML = "";
  state.stickers.forEach((s, i) => {
    const tile = document.createElement("button");
    tile.className = "tile checker" + (state.selected.has(s.id) ? " sel" : "");
    tile.style.animationDelay = newFirst && i === 0 ? "0s" : `${Math.min(i, 8) * 30}ms`;
    tile.innerHTML = `<img src="${s.png}" alt="" loading="lazy"><span class="tick"><svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></span>`;
    tile.onclick = () => (state.selecting ? toggle(s.id, tile) : openDetail(s));
    $("grid").appendChild(tile);
  });
}

function toggle(id, tile) {
  state.selected.has(id) ? state.selected.delete(id) : state.selected.add(id);
  tile.classList.toggle("sel", state.selected.has(id));
  haptic();
  refreshButtons();
}

function setSelecting(on) {
  state.selecting = on;
  if (!on) state.selected.clear();
  $("collection").classList.toggle("selecting", on);
  $("selectBtn").textContent = on ? "Cancel" : "Select";
  renderGrid();
  refreshButtons();
}

function openSheet(name) {
  state.open = name;
  $("scrim").classList.add("on");
  $(name + "Sheet").classList.add("on");
  refreshButtons();
}

function closeSheet() {
  if (!state.open) return setSelecting(false);
  $(state.open + "Sheet").classList.remove("on");
  $("scrim").classList.remove("on");
  state.open = null;
  refreshButtons();
}

function openDetail(s) {
  state.current = s;
  state.thumbUrl = null;
  $("detailImg").src = s.png;
  $("detailPrompt").textContent = `“${s.prompt}” · ${s.style}`;
  $("thumbForm").hidden = true;
  $("thumbOut").hidden = true;
  $("toThumb").classList.remove("on");
  openSheet("detail");
}

function openExport() {
  const picked = state.stickers.filter((s) => state.selected.has(s.id));
  $("exportTitle").textContent = `Export ${picked.length} sticker${picked.length > 1 ? "s" : ""}`;
  $("exportStrip").innerHTML = picked.map((s) => `<div class="checker"><img src="${s.png}" alt=""></div>`).join("");
  openSheet("export");
}

function pickChip(group, chip) {
  document.querySelectorAll(`#${group} .chip`).forEach((c) => c.classList.remove("on"));
  chip.classList.add("on");
  haptic();
}

document.querySelectorAll("#styles .chip").forEach((chip) =>
  chip.addEventListener("click", () => { pickChip("styles", chip); state.style = chip.dataset.style; }));
document.querySelectorAll("#scenes .chip").forEach((chip, i) => {
  if (i === 0) state.scene = chip.dataset.scene;
  chip.addEventListener("click", () => { pickChip("scenes", chip); state.scene = chip.dataset.scene; state.thumbUrl = null; refreshButtons(); });
});
document.querySelectorAll(".idea").forEach((b) => b.addEventListener("click", () => { $("prompt").value = b.textContent; haptic(); }));
$("prompt").addEventListener("input", (e) => { e.target.style.height = "auto"; e.target.style.height = e.target.scrollHeight + "px"; });
$("selectBtn").onclick = () => setSelecting(!state.selecting);
$("scrim").onclick = closeSheet;
$("toThumb").onclick = () => { $("thumbForm").hidden = !$("thumbForm").hidden; $("toThumb").classList.toggle("on"); haptic(); refreshButtons(); };
$("thumbTitle").oninput = () => { state.thumbUrl = null; refreshButtons(); };
