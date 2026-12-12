"use strict";
const wsProfile = document.getElementById("workspaceProfile");
const wsInspector = document.getElementById("sourceInspector");
const wsWorkspace = document.getElementById("sourceWorkspace");
const wsDetail = document.getElementById("sourceDetail");
const wsBackButton = document.getElementById("sourceBack");
const wsNarrow = matchMedia("(max-width: 899px)");
const wsScoreButton = document.getElementById("scoreSources");
const wsOfflineScore = document.getElementById("offlineScore");
const wsIntakeToggle = document.getElementById("intakeToggle");
const wsRequests = document.getElementById("sourceRequests");
const wsFileInput = document.getElementById("sourceFiles");
const wsClearFiles = document.getElementById("clearSourceFiles");
const wsSelected = new Set();
let wsOpened = null;
let wsReturnToLibrary = null;
let wsDetailGeneration = 0;
let wsFiles = [];

function wsSourcesLoaded(sources) {
  const ids = new Set(sources.map((source) => source.id));
  for (const id of wsSelected) if (!ids.has(id)) wsSelected.delete(id);
  wsSyncSelection();
  const opened = wsOpened && sources.find((source) => source.id === wsOpened.id);
  if (wsOpened && !opened) return wsResetInspector();
  wsOpened = opened;
  return null;
}

function wsSyncSelection() {
  document.getElementById("sourceSelection").textContent = wsSelected.size + " selected";
  syncDeleteSelected();
  wsScoreButton.disabled = !wsSelected.size;
  wsScoreButton.textContent = wsSelected.size ? "Score selected (" + wsSelected.size + ")" : "Score selected sources";
}

function wsSourceControls(source) {
  const title = source.title || "(untitled)";
  const check = wsNode("input", null, {
    type: "checkbox", "aria-label": "Select source: " + title, "data-source-control": "pick"
  });
  check.checked = wsSelected.has(source.id);
  check.addEventListener("change", () => {
    if (check.checked) wsSelected.add(source.id); else wsSelected.delete(source.id);
    wsSyncSelection();
  });
  const label = wsNode("label", null, {class: "check-label source-pick"});
  label.append(check);
  const open = wsNode("button", null, {
    type: "button", class: "source-open", title, "data-source-control": "open",
    "aria-label": "Open source: " + title
  });
  if (wsOpened?.id === source.id) open.setAttribute("aria-current", "true");
  open.append(wsNode("span", title, {class: "media-title"}), wsNode("span", sourceFacts(source, true), {class: "media-facts"}));
  open.addEventListener("click", () => wsOpen(source, open));
  return [label, open];
}

function wsSettings(score = false, duplicates = false) {
  return {profile: wsProfile.value, score, duplicates_only: duplicates,
    offline: wsOfflineScore.checked,
    model: document.getElementById("scoringModel").value.trim() || null,
    transcription_model: document.getElementById("transcriptionModel").value,
    threshold: Number(document.getElementById("duplicateThreshold").value)};
}
function wsSetIntake(expanded) {
  wsIntakeToggle.setAttribute("aria-expanded", String(expanded));
  wsIntakeToggle.classList.toggle("primary", !expanded);
  wsIntakeToggle.textContent = expanded ? "Close intake" : "Add sources";
  document.getElementById("intake").hidden = !expanded;
  document.getElementById("intakeActions").hidden = !expanded;
  wsScoreButton.hidden = expanded;
  document.getElementById("checkDuplicates").hidden = expanded;
}

function wsSetFiles(files) {
  wsFiles = files;
  document.getElementById("sourceFilesLabel").textContent = files.length === 1
    ? files[0].name
    : files.length ? files.length + " files selected" : "or drop media here";
  wsClearFiles.hidden = !files.length;
}

function wsClearFileSelection() {
  wsFileInput.value = "";
  wsSetFiles([]);
}

async function wsImport(score) {
  const input = wsRequests.value;
  const requests = input.split("\n").map((s) => s.trim()).filter(Boolean);
  if (wsFiles.length && requests.length) { wsRenderRun("Add files and URL/path entries as separate batches."); return; }
  const files = wsFiles.length ? wsFiles : null;
  // An accepted batch owns its input. Preserve edits made during admission.
  const accepted = () => {
    if (files && wsFiles === files) wsClearFileSelection();
    if (!files && wsRequests.value === input) wsRequests.value = "";
  };
  await wsSubmit(files ? "api/runs/files" : "api/runs", files ? wsSettings(score) : {...wsSettings(score), requests}, files, accepted);
}

function wsResetInspector(restoreFocus = false) {
  const focus = restoreFocus || wsInspector.contains(document.activeElement);
  const restore = wsReturnToLibrary || (focus ? {id: wsOpened?.id} : null);
  sourceLibraryButton(wsOpened?.id)?.removeAttribute("aria-current");
  wsOpened = null;
  ++wsDetailGeneration;
  wsWorkspace.classList.remove("detail-open");
  wsDetail.replaceChildren(wsNode("p", "Open a source to inspect its media and transcript.", {class: "empty"}));
  wsReturnToLibrary = null;
  return restore;
}

function wsRestoreLibrary(restore) {
  if (!restore) return;
  const button = sourceLibraryButton(restore.id);
  if (button && wsNarrow.matches && restore.offset != null) {
    window.scrollBy(0, button.getBoundingClientRect().top - restore.offset);
    button.focus({preventScroll: true});
  } else {
    (button || document.getElementById("sourceFilter")).focus();
  }
}

function wsSetPlayerSource(video, error, source) {
  const url = source.size_bytes != null ? source.media_url : null;
  if (url && video.getAttribute("src") !== url) {
    error.textContent = "";
    video.src = url;
  } else if (!url) {
    if (video.hasAttribute("src")) {
      video.removeAttribute("src");
      video.load();
    }
    error.textContent = "Cached media is missing. Add the original source again to restore playback.";
  }
}

async function wsOpen(source, button = null) {
  const generation = ++wsDetailGeneration;
  const profile = wsProfile.value;
  if (button) {
    wsReturnToLibrary = wsNarrow.matches ? {id: source.id, offset: button.getBoundingClientRect().top} : null;
  }
  sourceLibraryButton(wsOpened?.id)?.removeAttribute("aria-current");
  wsOpened = source;
  sourceLibraryButton(source.id)?.setAttribute("aria-current", "true");
  wsWorkspace.classList.add("detail-open");
  wsDetail.replaceChildren(wsNode("p", "Loading source…", {role: "status"}));
  wsInspector.scrollTop = 0;
  if (button && wsNarrow.matches) {
    wsBackButton.focus({preventScroll: true});
    window.scrollTo(0, 0);
  }
  try {
    const [detail, slices] = await Promise.all([
      wsRequest("api/sources/" + encodeURIComponent(source.id)),
      wsRequest("api/slices?profile=" + encodeURIComponent(profile) + "&source=" + encodeURIComponent(source.id)),
    ]);
    if (generation !== wsDetailGeneration || profile !== wsProfile.value) return;
    const titleText = source.title || "Untitled source";
    const title = wsNode("h2", titleText, {class: "title", title: titleText});
    const heading = wsNode("div", null, {class: "source-heading"});
    heading.append(title, wsNode("p", sourceFacts(source, true), {class: "media-facts"}));
    const video = wsNode("video", null, {id: "fullSourceVideo", controls: "", preload: "metadata", playsinline: ""});
    const error = wsNode("p", "", {class: "operational error source-playback-error", role: "status"});
    video.addEventListener("error", () => { error.textContent = "This source cannot play in this browser. Check the cached file or import a browser-compatible encoding; automatic conversion is unavailable."; });
    wsSetPlayerSource(video, error, source);
    const player = wsNode("div", null, {class: "source-player"}); player.append(video);
    const form = wsNode("div", null, {class: "segment-form"});
    const start = wsNode("input", null, {id: "manualStart", type: "number", min: "0", step: "any", value: "0", "aria-label": "Manual start seconds"});
    const end = wsNode("input", null, {id: "manualEnd", type: "number", min: "0", step: "any", value: String(source.duration_s || 0), "aria-label": "Manual end seconds"});
    for (const [name, input, mark] of [["Start (seconds)", start, "Mark start"], ["End (seconds)", end, "Mark end"]]) {
      const label = wsNode("label", name); label.append(input);
      const b = wsNode("button", mark); b.addEventListener("click", () => { input.value = String(video.currentTime); });
      const field = wsNode("div", null, {class: "segment-field"}); field.append(label, b); form.append(field);
    }
    // Stored durations can be rounded metadata; an untouched End follows the media.
    video.addEventListener("loadedmetadata", () => { if (end.value === String(source.duration_s || 0) && Number.isFinite(video.duration)) end.value = String(video.duration); });
    let intervalEnd = null;
    video.addEventListener("timeupdate", () => { if (intervalEnd !== null && video.currentTime >= intervalEnd) { video.pause(); intervalEnd = null; } });
    const msg = wsNode("p", "", {class: "operational", role: "status"});
    function interval() {
      const a = Number(start.value), b = Number(end.value);
      if (!start.value || !end.value || !Number.isFinite(a) || !Number.isFinite(b) || a < 0 || a >= b || (Number.isFinite(video.duration) && b > video.duration)) throw new Error("Choose 0 ≤ start < end within the source.");
      return [a, b];
    }
    const preview = wsNode("button", "Preview interval");
    preview.addEventListener("click", async () => { try { const [a, b] = interval(); video.currentTime = a; intervalEnd = b; await video.play(); msg.textContent = "Previewing interval"; } catch (err) { msg.textContent = err.message; } });
    const save = wsNode("button", "Save manual segment", {class: "primary"});
    save.addEventListener("click", async () => {
      if (save.disabled) return;
      try {
        const [target_in, target_out] = interval(); save.disabled = true;
        const result = await wsRequest("api/sources/" + encodeURIComponent(source.id) + "/manual", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({profile, target_in, target_out})});
        if (generation !== wsDetailGeneration) return;
        msg.replaceChildren(document.createTextNode("Saved manual segment · reviewed, unselected. "), wsNode("a", "View in Review", {href: "./?source=" + encodeURIComponent(result.source_id) + "&kind=manual&status=reviewed&profile=" + encodeURIComponent(profile) + "&slice=" + encodeURIComponent(result.id)}));
        try {
          const fresh = await wsRequest("api/slices?profile=" + encodeURIComponent(profile) + "&source=" + encodeURIComponent(source.id));
          if (generation === wsDetailGeneration) wsInspector.querySelector(".source-segment-rows")?.replaceWith(wsSegmentRows(fresh));
        } catch (err) { msg.append(document.createTextNode(" Segment list could not refresh: " + err.message)); }
      } catch (err) { msg.textContent = err.message; } finally { save.disabled = false; }
    });
    form.append(preview, save);
    const manual = wsNode("section", null, {class: "source-manual", "aria-labelledby": "manualSegmentTitle"});
    manual.append(wsNode("h3", "Manual segment", {id: "manualSegmentTitle"}), error, form, msg);
    const primary = wsNode("div", null, {class: "source-preview"});
    primary.append(heading, player, manual);

    const transcript = wsNode("div", detail.transcript || "No transcript text. Manual segments are still available.", {class: "source-transcript"});
    const transcriptSection = wsNode("section", null, {"aria-labelledby": "sourceTranscriptHeading"});
    transcriptSection.append(wsNode("h3", "Full transcript · " + detail.transcription_state,
      {id: "sourceTranscriptHeading", class: "source-section-heading"}), transcript);

    const supplement = wsNode("div", null, {class: "source-supplement"});
    supplement.append(transcriptSection, wsSegmentSummary(slices, profile, source), sourceDetails(source));
    wsDetail.replaceChildren(primary, supplement);
  } catch (err) {
    if (generation === wsDetailGeneration) {
      const fallback = wsNode("div", null, {class: "source-supplement"});
      fallback.append(sourceDetails(source));
      wsDetail.replaceChildren(wsNode("p", err.message, {class: "error", role: "status"}), fallback);
    }
  }
}
function wsSegmentRows(slices) {
  const rows = wsNode("div", null, {class: "source-segment-rows"});
  for (const slice of slices) rows.append(wsNode("p", (slice.origin === "manual" ? "Manual / unscored" : "Score " + slice.score.toFixed(2)) + " · " + slice.target_in + "–" + slice.target_out + "s · " + slice.status, {class: "operational"}));
  if (!slices.length) rows.append(wsNode("p", "No segments under this profile.", {class: "operational"}));
  return rows;
}

function wsSegmentSummary(slices, profile, source) {
  const summary = wsNode("section", null, {class: "source-segments", "aria-labelledby": "sourceSegmentsHeading"});
  summary.append(wsNode("h3", "Segments · " + profile, {id: "sourceSegmentsHeading"}), wsSegmentRows(slices),
    wsNode("a", "Review this source", {href: "./?source=" + encodeURIComponent(source.id) + "&status="}));
  return summary;
}
async function wsBatchFinished() {
  await load();
  if (!wsOpened) return;
  const generation = wsDetailGeneration, profile = wsProfile.value, id = wsOpened.id;
  try {
    const [detail, slices] = await Promise.all([
      wsRequest("api/sources/" + encodeURIComponent(id)),
      wsRequest("api/slices?profile=" + encodeURIComponent(profile) + "&source=" + encodeURIComponent(id)),
    ]);
    if (generation !== wsDetailGeneration || profile !== wsProfile.value || wsOpened?.id !== id) return;
    const video = wsInspector.querySelector("video");
    if (video) wsSetPlayerSource(video, wsInspector.querySelector(".source-playback-error"), wsOpened);
    const fullTitle = wsOpened.title || "Untitled source";
    const title = wsInspector.querySelector(".source-heading .title");
    if (title) { title.textContent = fullTitle; title.title = fullTitle; }
    const facts = wsInspector.querySelector(".source-heading .media-facts");
    if (facts) facts.textContent = sourceFacts(wsOpened, true);
    const metadata = wsInspector.querySelector(".source-details");
    if (metadata) {
      metadata.querySelector(".title").textContent = fullTitle;
      metadata.querySelector(".media-ref").textContent = wsOpened.ref;
      metadata.querySelector(".media-facts").textContent = sourceFacts(wsOpened);
    }
    const transcript = wsInspector.querySelector(".source-transcript");
    if (transcript) transcript.textContent = detail.transcript || "No transcript text. Manual segments are still available.";
    const heading = document.getElementById("sourceTranscriptHeading");
    if (heading) heading.textContent = "Full transcript · " + detail.transcription_state;
    wsInspector.querySelector(".source-segment-rows")?.replaceWith(wsSegmentRows(slices));
  } catch (err) { wsRenderRun("Source results could not refresh: " + err.message); }
}
wsProfile.addEventListener("change", () => { localStorage.setItem("ricesearcher.profile", wsProfile.value); if (wsOpened) wsOpen(wsOpened); });
wsBackButton.addEventListener("click", () => wsRestoreLibrary(wsResetInspector(true)));
wsNarrow.addEventListener("change", (event) => {
  const active = document.activeElement;
  if (!wsOpened || (active !== document.body && active?.getClientRects().length)) return;
  const next = event.matches ? wsBackButton : sourceLibraryButton(wsOpened.id) || document.getElementById("sourceFilter");
  next.focus();
});
wsOfflineScore.addEventListener("change", () => {
  document.getElementById("offlineScoreMode").hidden = !wsOfflineScore.checked;
});
wsIntakeToggle.addEventListener("click", () => wsSetIntake(wsIntakeToggle.getAttribute("aria-expanded") === "false"));
document.getElementById("addOnly").addEventListener("click", () => wsImport(false));
document.getElementById("addScore").addEventListener("click", () => wsImport(true));
document.getElementById("scoreSources").addEventListener("click", () => wsSubmit("api/runs", {...wsSettings(true), source_ids: [...wsSelected]}));
document.getElementById("checkDuplicates").addEventListener("click", () => wsSubmit("api/runs", wsSettings(false, true)));
const choose = document.getElementById("chooseSourceFiles");
choose.addEventListener("click", () => wsFileInput.click());
wsClearFiles.addEventListener("click", () => {
  wsClearFileSelection();
  choose.focus();
});
wsFileInput.addEventListener("change", () => wsSetFiles([...wsFileInput.files]));
const drop = document.getElementById("fileDrop");
drop.addEventListener("dragover", (event) => {
  event.preventDefault();
  drop.classList.add("dragging");
});
drop.addEventListener("dragleave", (event) => {
  if (!drop.contains(event.relatedTarget)) drop.classList.remove("dragging");
});
drop.addEventListener("drop", (event) => {
  event.preventDefault();
  drop.classList.remove("dragging");
  if (!event.dataTransfer.files.length) return;
  wsFileInput.files = event.dataTransfer.files;
  wsSetFiles([...wsFileInput.files]);
});
(async () => {
  try {
    const [profiles, settings] = await Promise.all([wsRequest("api/profiles"), wsRequest("api/settings")]);
    wsProfile.replaceChildren(...profiles.map((p) => wsNode("option", p.name + " (" + p.id + ")", {value: p.id})));
    document.getElementById("transcriptionModel").value = settings.transcription_model;
    document.getElementById("duplicateThreshold").value = settings.threshold;
    const saved = localStorage.getItem("ricesearcher.profile");
    if (profiles.some((p) => p.id === saved)) wsProfile.value = saved;
    document.getElementById("credentialsNote").textContent = settings.scoring_available ? "Scoring uses the configured API model, or choose offline scoring." : "Scoring credentials are missing. Add only and manual segments work; choose offline scoring to score without an API key.";
  } catch (err) { wsRenderRun(err.message); }
})();
