const tg = window.Telegram.WebApp;
const inTelegram = tg.initData !== "";
const INIT = inTelegram ? tg.initData : "dev";

async function api(path, body) {
  const res = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json", "X-Init-Data": INIT },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Something went wrong.");
  return data;
}

function haptic(kind) {
  if (!inTelegram) return;
  if (kind === "ok") tg.HapticFeedback.notificationOccurred("success");
  else if (kind === "error") tg.HapticFeedback.notificationOccurred("error");
  else tg.HapticFeedback.selectionChanged();
}

function mainButton(text, busy = false) {
  if (!inTelegram) {
    $("fallbackMain").hidden = !text;
    $("fallbackMain").textContent = text;
    $("fallbackMain").disabled = busy;
    return;
  }
  if (!text) return tg.MainButton.hide();
  tg.MainButton.setText(text);
  tg.MainButton.show();
  busy ? tg.MainButton.showProgress() : tg.MainButton.hideProgress();
}

function refreshButtons() {
  const n = state.selected.size;
  if (state.open === "export") mainButton("");
  else if (state.open === "detail") mainButton($("thumbForm").hidden ? "" : state.thumbUrl ? "Save thumbnail" : "Make thumbnail", state.busy);
  else if (state.selecting) mainButton(n ? `Export (${n})` : "");
  else mainButton("Generate sticker", state.busy);
  if (inTelegram) state.open || state.selecting ? tg.BackButton.show() : tg.BackButton.hide();
}

function onMainButton() {
  if (state.open === "detail") return makeThumbnail();
  if (state.selecting) return openExport();
  generate();
}

async function generate() {
  const prompt = $("prompt").value.trim();
  if (!prompt) return toast("Describe your sticker first");
  if (state.busy) return;
  state.busy = true;
  refreshButtons();
  $("stage").dataset.state = "drawing";
  showStep(0);
  try {
    const sticker = await api("/api/generate", { prompt, style: state.style });
    showStep(1); await sleep(350);
    showStep(2); await sleep(350);
    await showResult(sticker);
    state.stickers.unshift(sticker);
    renderGrid(true);
    haptic("ok");
  } catch (e) {
    $("stage").dataset.state = "empty";
    haptic("error");
    toast(e.message);
  }
  state.busy = false;
  refreshButtons();
}

function download(url, fileName) {
  if (inTelegram) tg.downloadFile({ url: url + "?download=1", file_name: fileName });
  else window.open(url + "?download=1");
}

async function exportTo(where) {
  const body = { title: $("packName").value || "My stickers", sticker_ids: [...state.selected] };
  try {
    if (where === "telegram") {
      const pack = await api("/api/pack", body);
      haptic("ok");
      tg.openTelegramLink(pack.url);
    } else {
      const zip = await api("/api/whatsapp", body);
      download(zip.url, zip.file_name);
    }
  } catch (e) {
    haptic("error");
    toast(e.message);
  }
}

async function makeThumbnail() {
  if (state.thumbUrl) return download(state.thumbUrl, "thumbnail.jpg");
  state.busy = true;
  refreshButtons();
  $("thumbOut").hidden = false;
  $("thumbOut").classList.add("busy");
  try {
    const body = { sticker_id: state.current.id, scene: state.scene, title: $("thumbTitle").value };
    const thumb = await api("/api/thumbnail", body);
    $("thumbImg").src = thumb.url;
    state.thumbUrl = thumb.url;
    haptic("ok");
  } catch (e) {
    $("thumbOut").hidden = true;
    toast(e.message);
  }
  $("thumbOut").classList.remove("busy");
  state.busy = false;
  refreshButtons();
}

$("again").onclick = generate;
$("saveOne").onclick = () => download(state.current.png, "sticker.png");
$("toTelegram").onclick = () => exportTo("telegram");
$("toWhatsApp").onclick = () => exportTo("whatsapp");
$("fallbackMain").onclick = onMainButton;

if (inTelegram) {
  tg.ready();
  tg.expand();
  tg.setHeaderColor("secondary_bg_color");
  tg.setBackgroundColor("secondary_bg_color");
  tg.MainButton.onClick(onMainButton);
  tg.BackButton.onClick(closeSheet);
}
refreshButtons();
api("/api/stickers").then((list) => { state.stickers = list; renderGrid(); });
