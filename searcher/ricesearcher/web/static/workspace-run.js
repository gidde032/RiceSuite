"use strict";
// A request is sent once. Every recovery path only observes that exact key.
let workspaceRun = null;
let workspaceBusy = false;
let workspaceTimer = null;
let workspaceGeneration = 0;
let workspaceRefreshed = "";
const WORKSPACE_ATTEMPT = "ricesearcher.processing.attempt";
function wsNode(tag, text, attrs = {}) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) if (!/^on/i.test(k)) n.setAttribute(k, v);
  if (text != null) n.textContent = text;
  return n;
}
function wsRenderRun(message = "") {
  const strip = document.getElementById("batchStrip");
  if (!strip) return;
  const run = workspaceRun;
  strip.hidden = !run && !message;
  const compact = strip.classList.contains("source-batch");
  const wasOpen = strip.querySelector("details")?.open || false;
  const previousScroll = strip.querySelector(".source-run-items")?.scrollTop || 0;
  const focused = strip.contains(document.activeElement) ? document.activeElement?.getAttribute("data-run-control") : null;
  strip.replaceChildren();
  if (message) {
    const help = compact && message.includes("ANTHROPIC_API_KEY")
      ? " To score offline, open Add sources, then enable Offline scoring in Advanced settings."
      : "";
    strip.append(wsNode("p", message + help, {class: "operational"}));
  }
  if (!run) return;
  const done = run.items.filter((i) => i.state === "complete").length;
  const details = wsNode("details", null, compact ? {class: "source-run-details"} : {});
  details.open = wasOpen;
  const disclosure = wsNode("summary", compact ? null : "Batch details · " + run.status, {"data-run-control": "details"});
  if (compact) {
    const line = wsNode("span", null, {class: "source-run-summary"});
    const stage = run.stage.replaceAll("_", " ");
    const hasErrors = !!run.duplicate_error || run.items.some((item) => item.state === "failed");
    const leftUnstarted = run.items.some((item) => item.state === "unstarted");
    let status = stage.charAt(0).toUpperCase() + stage.slice(1);
    if (run.status === "failed") status = "Batch failed";
    else if (run.status === "complete") {
      if (leftUnstarted) status = hasErrors ? "Stopped with errors" : "Stopped";
      else if (hasErrors) status = "Finished with errors";
    }
    const count = run.items.length ? done + " of " + run.items.length + " complete · " : "";
    const mode = run.options?.score && run.options.offline ? " · Offline scoring" : "";
    line.append(wsNode("strong", status), wsNode("span", count + run.profile + mode));
    disclosure.append(line, wsNode("span", "Batch details", {class: "source-run-label"}));
  } else {
    strip.append(wsNode("strong", "Processing · " + run.profile + " · " + done + " / " + run.items.length + " · " + run.stage));
  }
  details.append(disclosure);
  const items = compact ? wsNode("div", null, {class: "source-run-items"}) : details;
  if (compact) details.append(items);
  for (const item of run.items) items.append(wsNode("p", item.request + " · " + item.state + " · " + item.stage + (item.error ? ": " + item.error : "") + (item.boundaries ? " · " + item.boundaries : ""), {class: "operational"}));
  if (run.detail) items.append(wsNode("p", run.detail, {class: "error"}));
  if (run.duplicate_error) items.append(wsNode("p", "Duplicate check failed: " + run.duplicate_error, {class: "error"}));
  strip.append(details);
  const actions = compact ? items : strip;
  if (run.status === "active") {
    const stop = wsNode("button", run.stop_requested ? "Stopping after current source" : "Stop after current source");
    stop.setAttribute("data-run-control", "stop");
    stop.disabled = run.stop_requested;
    stop.addEventListener("click", async () => {
      if (compact && document.activeElement === stop) disclosure.focus({preventScroll: true});
      stop.disabled = true;
      try { workspaceRun = await wsRequest("api/runs/" + run.id + "/stop", {method: "POST"}); wsRenderRun(); }
      catch (err) { wsRenderRun(err.message); }
    });
    actions.append(stop);
  } else if (run.items.some((i) => i.state === "failed") || run.duplicate_error) {
    const retry = wsNode("button", "Retry failed work", {"data-run-control": "retry"});
    retry.addEventListener("click", () => wsSubmit("api/runs/" + run.id + "/retry", {}));
    actions.append(retry);
  }
  if (compact) items.scrollTop = previousScroll;
  if (focused) {
    const control = strip.querySelector(`[data-run-control="${focused}"]`);
    (control && !control.disabled ? control : details.querySelector("summary"))?.focus({preventScroll: true});
  }
}
async function wsRequest(url, init) {
  const res = await fetch(url, init);
  const data = await res.json();
  if (!res.ok) { const error = new Error(typeof data.detail === "string" ? data.detail : "HTTP " + res.status); error.status = res.status; throw error; }
  return data;
}
function wsAttempt() { return crypto.randomUUID(); }
async function wsSubmit(url, data, files = null, onAccepted = null) {
  if (workspaceBusy || (workspaceRun && workspaceRun.status === "active")) return;
  workspaceBusy = true;
  const key = wsAttempt();
  try { localStorage.setItem(WORKSPACE_ATTEMPT, key); } catch (_) { /* optional persistence */ }
  let init;
  if (files) {
    const form = new FormData();
    form.append("attempt_key", key);
    form.append("settings_json", JSON.stringify(data));
    for (const file of files) form.append("files", file);
    init = {method: "POST", body: form};
  } else init = {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({...data, attempt_key: key})};
  wsRenderRun("Starting batch…");
  try {
    workspaceRun = await wsRequest(url, init);
    if (onAccepted) onAccepted();
    wsRenderRun();
    await wsObserve(key);
  } catch (err) {
    if (err.status >= 400 && err.status < 500) {
      try { localStorage.removeItem(WORKSPACE_ATTEMPT); } catch (_) { /* optional persistence */ }
      wsRenderRun("Batch not started: " + err.message);
      return;
    }
    // A lost response must never replay a paid operation. Recovery reads only.
    wsRenderRun("Start response unavailable: " + err.message + ". Checking this attempt only.");
    await wsObserve(key);
  } finally { workspaceBusy = false; }
}
async function wsObserve(key, generation = ++workspaceGeneration) {
  clearTimeout(workspaceTimer);
  try {
    const res = await fetch("api/runs/" + encodeURIComponent(key));
    if (generation !== workspaceGeneration) return;
    if (res.status === 404) {
      workspaceRun = null;
      wsRenderRun("Run unavailable after expiry or restart. Nothing was replayed. Inspect retained sources and explicitly start unfinished work.");
      return;
    }
    if (!res.ok) throw new Error("HTTP " + res.status);
    const run = await res.json();
    if (generation !== workspaceGeneration) return;
    workspaceRun = run;
    wsRenderRun();
    if (run.status !== "active") {
      if (workspaceRefreshed !== run.id && typeof wsBatchFinished === "function") { workspaceRefreshed = run.id; wsBatchFinished(); }
      return;
    }
  } catch (err) { wsRenderRun("Connection lost. Last known progress retained; observing only. " + err.message); }
  if (generation === workspaceGeneration) workspaceTimer = setTimeout(() => wsObserve(key, generation), 700);
}
async function wsDiscover(generation = ++workspaceGeneration) {
  clearTimeout(workspaceTimer);
  let remembered;
  try { remembered = localStorage.getItem(WORKSPACE_ATTEMPT); } catch (_) { /* unavailable */ }
  try {
    const data = await wsRequest("api/runs/current");
    if (generation !== workspaceGeneration) return;
    if (data.run) { workspaceRun = data.run; wsRenderRun(); if (data.run.status === "active") await wsObserve(data.run.id, generation); }
    else if (remembered) await wsObserve(remembered, generation);
  } catch (err) {
    if (generation !== workspaceGeneration) return;
    wsRenderRun("Processing progress unavailable: " + err.message);
    if (remembered) await wsObserve(remembered, generation);
    else workspaceTimer = setTimeout(() => wsDiscover(generation), 700);
  }
}
wsDiscover();
