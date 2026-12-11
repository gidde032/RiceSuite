"use strict";
// RiceSearcher Media management. Lists every stored source (url + cached media)
// and lets the maintainer full-purge chosen sources or the whole cache. Deletes are
// LOCAL only — no external surface is ever contacted. Content strings go through
// textContent (via el()); el() refuses on* attributes, and source URLs are
// rendered as text (never an href) so a hostile ref can't become javascript:.

const listEl = document.getElementById("list");
const countEl = document.getElementById("count");
const statusEl = document.getElementById("status");
const sourceFilter = document.getElementById("sourceFilter");
const deleteSelectedBtn = document.getElementById("deleteSelectedBtn");
const clearAllBtn = document.getElementById("clearAllBtn");
let mediaSources = null;
let mediaRows = new Map();
let mediaLoadGeneration = 0;
let cleanupInProgress = false;

sourceFilter.addEventListener("input", () => {
  renderSources();
  listEl.scrollTop = 0;
});

deleteSelectedBtn.addEventListener("click", deleteSelected);
clearAllBtn.addEventListener("click", confirmClearAll);

// Tracks the 5s "disarm" timer for the clear-all confirm so a stale timer from
// an earlier arm cycle can never silently disarm a later one (review finding).
let clearArmTimer = null;

function setStatusMsg(text, isError) {
  statusEl.textContent = text || "";
  statusEl.classList.toggle("error", !!isError);
}

async function load(refreshContext = "") {
  const generation = ++mediaLoadGeneration;
  let sources;
  try {
    const res = await fetch("api/sources");
    if (!res.ok) throw new Error("HTTP " + res.status);
    sources = await res.json();
  } catch (err) {
    if (generation !== mediaLoadGeneration) return;
    if (mediaSources) setStatusMsg(refreshContext + "Failed to refresh sources: " + err.message, true);
    else {
      listEl.replaceChildren(el("div", {class: "empty"}, "Failed to load media: " + err.message));
      countEl.textContent = "";
    }
    return;
  }
  if (generation !== mediaLoadGeneration) return;
  applySources(sources);
}

function applySources(sources) {
  mediaSources = sources;
  const restore = wsSourcesLoaded(sources);
  renderSources(true);
  if (restore) wsRestoreLibrary(restore);
}

function renderSources(preservePosition = false) {
  if (!mediaSources) return;
  const query = sourceFilter.value.trim().toLowerCase();
  const visibleSources = query
    ? mediaSources.filter(({title, ref}) => [title, ref].some((value) => value?.toLowerCase().includes(query)))
    : mediaSources;
  countEl.textContent = query
    ? visibleSources.length + " of " + mediaSources.length
    : mediaSources.length + (mediaSources.length === 1 ? " source" : " sources");

  const active = document.activeElement;
  const activeId = active?.closest?.(".media-row")?.dataset.id;
  let anchor;
  let offset;
  if (preservePosition && listEl.scrollTop > 0) {
    const bounds = listEl.getBoundingClientRect();
    anchor = [...mediaRows.values()].find((row) => row.getBoundingClientRect().bottom > bounds.top);
    offset = anchor?.getBoundingClientRect().top;
  }
  const nextRows = new Map(visibleSources.map((source) => [source.id, row(source)]));
  const oldScrollTop = listEl.scrollTop;
  mediaRows = nextRows;
  if (nextRows.size) listEl.replaceChildren(...nextRows.values());
  else listEl.replaceChildren(el("p", {class: "empty"}, query
    ? "No matching sources."
    : "No stored media. Use Add sources to import a video or audio file."));
  if (preservePosition) {
    listEl.scrollTop = oldScrollTop;
    const nextAnchor = anchor && mediaRows.get(anchor.dataset.id);
    if (nextAnchor) listEl.scrollTop += nextAnchor.getBoundingClientRect().top - offset;
  }
  if (activeId) {
    const replacement = mediaRows.get(activeId)?.querySelector(`[data-source-control="${active.dataset.sourceControl}"]`);
    (replacement || sourceFilter).focus({preventScroll: true});
  }
}

function row(source) {
  return el("article", {class: "media-row", "data-id": source.id}, wsSourceControls(source));
}

function sourceLibraryButton(id) {
  return mediaRows.get(id)?.querySelector(".source-open");
}

function sourceFacts(source, compact = false) {
  const facts = [source.slice_count + (source.slice_count === 1 ? " segment" : " segments")];
  if (source.duration_s) facts.unshift(fmtDur(source.duration_s));
  if (source.size_bytes == null) facts.push("media missing");
  else if (!compact) facts.push(fmtBytes(source.size_bytes));
  if (!compact && source.acquired_at) facts.push(source.acquired_at.slice(0, 10));
  return facts.join(" · ");
}

function sourceDetails(source) {
  const section = el("section", {class: "source-details", "aria-labelledby": "sourceDetailsHeading"},
    el("h3", {id: "sourceDetailsHeading", class: "source-section-heading", tabindex: "-1"}, "Source details"));
  const ref = el("p", {class: "media-ref"}, source.ref); // text, never a link
  const facts = el("p", {class: "media-facts"}, sourceFacts(source));
  const msg = el("p", {class: "card-msg", role: "status"});
  const actions = el("div", {class: "media-actions"});
  const delBtn = el("button", {class: "danger", type: "button"}, "Delete source…");
  delBtn.addEventListener("click", () => armDelete(actions, delBtn, source, msg));
  actions.append(delBtn);
  section.append(el("p", {class: "title"}, source.title || "Untitled source"), ref, facts, actions, msg);
  return section;
}

// Two-step confirm: a destructive full-purge (row + transcript + slices + file)
// should never fire on a single stray click.
function armDelete(actions, delBtn, s, msg) {
  const confirmBtn = el("button", { class: "danger", type: "button" }, "Confirm delete");
  const cancelBtn = el("button", { type: "button" }, "Cancel");
  confirmBtn.addEventListener("click", () => doDelete(s, msg, confirmBtn, cancelBtn));
  cancelBtn.addEventListener("click", () => { actions.replaceChildren(delBtn); delBtn.focus(); });
  actions.replaceChildren(confirmBtn, cancelBtn);
  confirmBtn.focus();
}

function syncDeleteSelected() {
  deleteSelectedBtn.disabled = cleanupInProgress || !wsSelected.size;
}

function setCleanupInProgress(active) {
  cleanupInProgress = active;
  clearAllBtn.disabled = active;
  syncDeleteSelected();
}

function deleteRequest(id) {
  return fetch("api/sources/" + encodeURIComponent(id) + "/delete", {method: "POST"});
}

async function doDelete(s, msg, confirmBtn, cancelBtn) {
  if (cleanupInProgress) {
    cardMsg(msg, "Another deletion is in progress.", true);
    return;
  }
  const heading = document.activeElement === confirmBtn ? document.getElementById("sourceDetailsHeading") : null;
  heading?.focus({preventScroll: true});
  disarmClearAll(clearAllBtn);
  setCleanupInProgress(true);
  confirmBtn.disabled = true;
  cancelBtn.disabled = true;
  cardMsg(msg, "deleting…", false);
  try {
    const res = await deleteRequest(s.id);
    if (!res.ok) {
      confirmBtn.disabled = false;
      cancelBtn.disabled = false;
      cardMsg(msg, "delete failed (" + res.status + ")", true);
      if (heading && document.activeElement === heading) confirmBtn.focus();
      return;
    }
    applySources(mediaSources.filter((source) => source.id !== s.id));
    setStatusMsg("deleted " + (s.title || s.id.slice(0, 8)), false);
    await load();  // refresh shared-media state after removing the confirmed source
  } catch (err) {
    confirmBtn.disabled = false;
    cancelBtn.disabled = false;
    cardMsg(msg, "delete failed: " + err.message, true);
    if (heading && document.activeElement === heading) confirmBtn.focus();
  } finally {
    setCleanupInProgress(false);
  }
}

async function deleteSelected() {
  if (cleanupInProgress || !wsSelected.size) return;
  const ids = [...wsSelected];
  const count = ids.length + (ids.length === 1 ? " selected source" : " selected sources");
  if (!window.confirm("Delete " + count + "? This includes any selected sources hidden by the filter. Their transcripts and segments will also be deleted.")) return;

  disarmClearAll(clearAllBtn);
  const moveFocus = document.activeElement === deleteSelectedBtn;
  if (moveFocus) sourceFilter.focus({preventScroll: true});
  setCleanupInProgress(true);
  setStatusMsg("Deleting " + count + "…", false);
  const removed = new Set();
  let deleted = 0;
  let notConfirmed = 0;
  let blocked = 0;
  try {
    for (const id of ids) {
      try {
        const response = await deleteRequest(id);
        if (response.ok) ++deleted;
        if (response.ok || response.status === 404) removed.add(id);
        else if (response.status === 409) {
          blocked = ids.length - removed.size - notConfirmed;
          break;
        } else ++notConfirmed;
      } catch {
        ++notConfirmed;
      }
    }
    applySources(mediaSources.filter((source) => !removed.has(source.id)));
    let message = "Deleted " + deleted + " of " + count + ".";
    const absent = removed.size - deleted;
    if (absent) message += " Already gone: " + absent + ".";
    if (notConfirmed) message += " Could not confirm deletion for " + notConfirmed + ".";
    if (blocked) message += " Processing is active. Deletion was blocked for " + blocked + ".";
    setStatusMsg(message, !!(notConfirmed || blocked));
    await load(message + " ");
  } finally {
    setCleanupInProgress(false);
  }
}

function confirmClearAll() {
  const btn = clearAllBtn;
  if (cleanupInProgress || btn.dataset.armed === "1") return;  // the armed click is handled by clearAll
  btn.dataset.armed = "1";
  btn.textContent = "Confirm delete all";
  setStatusMsg("clearing the cache deletes every source, transcript, and scored slice — click again to confirm.", true);
  // second click within 5s purges; otherwise disarm. Clear any prior timer so a
  // re-arm never leaves an older timer running against the new cycle.
  btn.addEventListener("click", clearAll, { once: true });
  clearTimeout(clearArmTimer);
  clearArmTimer = setTimeout(() => disarmClearAll(btn), 5000);
}

function disarmClearAll(btn) {
  clearTimeout(clearArmTimer);
  clearArmTimer = null;
  btn.dataset.armed = "";
  btn.textContent = "Delete all";
  btn.removeEventListener("click", clearAll);
}

async function clearAll() {
  if (cleanupInProgress) return;
  disarmClearAll(clearAllBtn);
  setCleanupInProgress(true);
  setStatusMsg("purging cache…", false);
  try {
    const res = await fetch("api/cache/clear", { method: "POST" });
    const d = await res.json();
    if (!res.ok) { setStatusMsg("clear failed: " + (d.detail || res.status), true); return; }
    applySources([]);
    setStatusMsg("purged " + d.sources_deleted + " source(s), removed " + d.files_removed + " file(s)", false);
    await load();
  } catch (err) {
    setStatusMsg("clear failed: " + err.message, true);
  } finally {
    setCleanupInProgress(false);
  }
}

function cardMsg(node, text, isError) {
  node.textContent = text || "";
  node.classList.toggle("error", !!isError);
}

function fmtBytes(n) {
  if (n < 1024) return n + " B";
  const units = ["KB", "MB", "GB", "TB"];
  let v = n / 1024, i = 0;
  while (v >= 1024 && i < units.length - 1) { v /= 1024; i++; }
  return v.toFixed(v < 10 ? 1 : 0) + " " + units[i];
}

function fmtDur(s) {
  const rounded = Math.round(s);
  const m = Math.floor(rounded / 60), sec = rounded % 60;
  return m + ":" + String(sec).padStart(2, "0");
}

// Tiny DOM helper (mirrors app.js): children may be a string, node, or array;
// attribute names starting with "on" are refused so a stray value can't become
// an event handler.
function el(tag, attrs, children) {
  const node = document.createElement(tag);
  for (const k in (attrs || {})) {
    if (/^on/i.test(k)) continue;
    node.setAttribute(k, attrs[k]);
  }
  if (children != null) {
    for (const ch of Array.isArray(children) ? children : [children]) {
      node.append(typeof ch === "string" ? document.createTextNode(ch) : ch);
    }
  }
  return node;
}

load();
