"""Required production Searcher browser contracts. All requests use fixtures.

No library, account, credentials, models, downloads or other pillars are opened.
The checked-in synthetic MP4 exercises real native playback and seeking.
"""

# Browser expressions stay together for readable assertion diagnostics.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
import mimetypes
import tempfile
from email.parser import BytesParser
from email.policy import default
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "searcher/ricesearcher/web/static"
VIEWPORTS = [
    (320, 800),
    (390, 844),
    (768, 1024),
    (899, 800),
    (900, 800),
    (1024, 768),
    (1366, 768),
    (1440, 900),
    (1920, 1080),
]
# Required scenario inventory: no missing or duplicate scenario may pass CI.
REQUIRED_SCENARIOS = {
    "native-playback-seek",
    "empty-library",
    "long-library-open-and-refresh",
    "library-filter-preserves-scoring-selection",
    "intake-progress-alignment-and-file-feedback",
    "narrow-back-restores-focus-and-scroll",
    "source-details-confirmed-delete",
    "delete-selected-includes-filtered-rows",
    "source-inspector-scrolls-through-visible-sections",
    "reload-observe-only",
    "frozen-run-profile",
    "active-run",
    "coarse-targets",
    "source-filter-refresh-preserves-choice",
    "invalid-manual-interval",
    "review-landing-defaults",
    "add-and-score-settings",
    "batch-details-focus-preserved",
    "completion-preserves-interval-playhead-focus",
    "unbroken-filename-overflow",
    "interval-preview",
    "source-read-error-back",
    "file-drop-admission",
    "stop-wiring",
    "computed-slate-roles-and-all-source-targets",
    "all-kind-order",
    "clear-files-then-path-intake",
    "combined-filters",
    "missing-media",
    "unsupported-media",
    "keyboard-focus",
    "duplicate-error",
    "playhead-marks",
    "on-demand-duplicates",
    "hidden-selected",
    "selected-source-score",
    "intake-add-only",
    "file-picker-admission",
    "manual-save-reveal",
    "explicit-scoring-retry",
    "spacing-injection",
    "failed-scoring",
    "narrow-back",
    "response-loss-observe-only",
    "review-header-rows",
    "manual-default-end-media-duration",
    "accepted-intake-clears-inputs",
    "manual-save-refreshes-segments",
    "laptop-form-above-fold",
    "workspace-control-heights",
    "segment-mark-grouping",
    "narrow-detail-hides-tools",
    "profiles-inset-alignment",
    "review-context-preview-clamp-stop",
    "review-marks-preserve-playback",
    "review-mark-validation",
    "review-saved-interval-stop",
    "review-boundary-pending-terminal",
    "review-boundary-keyboard-geometry",
    "review-method-labels",
    "review-context-follows-visible-edits",
    "review-reset-original-bounds",
    "review-window-preview-seek-stop",
}

PROFILES = [
    {"id": "fixture", "name": "Fixture profile", "version": "1", "selected": 2},
    {"id": "other", "name": "Other", "version": "1", "selected": 0},
]
SOURCES = [
    {
        "id": "source",
        "title": "Long title " * 30,
        "ref": "/synthetic/source.mp4",
        "kind": "local",
        "channel": "",
        "media_url": "cache/source.mp4",
        "size_bytes": 1000,
        "duration_s": 12,
        "acquired_at": "2026-10-22",
        "slice_count": 4,
    },
    {
        "id": "missing",
        "title": "Missing media",
        "ref": "fixture",
        "kind": "local",
        "media_url": None,
        "size_bytes": None,
        "duration_s": 12,
        "slice_count": 0,
    },
]
SLICES = [
    {
        "id": f"slice-{n}",
        "source_id": "source" if n < 4 else "missing",
        "source_title": "Long title " * 30,
        "profile_id": "fixture",
        "status": "selected" if n < 2 else "handed_off" if n == 4 else "candidate",
        "origin": "manual" if n == 0 else "scored",
        "score": None if n == 0 else 0.8 - n * 0.01,
        "heuristic_score": None if n == 0 else 0.5,
        "scorer_model": "" if n == 0 else "heuristic-offline",
        "media_url": "cache/source.mp4",
        "target_in": 1,
        "target_out": 4,
        "rights_risk": "low",
        "rationale": "Fixture rationale",
        "transcript_span": "Full transcript " * 30,
        "stale": n != 0,
        "dup_of": "canonical" if n == 2 else None,
        "dup_label": "Possible fixture duplicate",
        "dup_kind": "overlap",
        "dup_score": 0.9,
        "created_at": f"2026-10-22T00:00:0{n}Z",
    }
    for n in range(5)
]
# Review boundary controls (RiceSuite #23): edges of the 12 s synthetic MP4.
_REFINED = {
    "methods": ["model-full"],
    "refinement": ["refined"],
    "needs_review": False,
    "model": "fixture-model",
}
_UNREFINED = {
    "methods": ["model-chunk"],
    "refinement": ["needs_more_context"],
    "needs_review": True,
    "model": "fixture-model",
}
BOUNDARY_SLICES = [
    {
        **SLICES[3],
        "id": "ctx-start",
        "target_in": 1,
        "target_out": 1.5,
        "original_window": [1, 1.5],
        "created_at": "2026-11-15T00:00:01Z",
        "extraction": _REFINED,
    },
    {
        **SLICES[3],
        "id": "ctx-end",
        "target_in": 10,
        "target_out": 11.5,
        "created_at": "2026-11-15T00:00:02Z",
        "extraction": _UNREFINED,
    },
    {
        **SLICES[3],
        "id": "terminal",
        "status": "handed_off",
        "created_at": "2026-11-15T00:00:03Z",
        "extraction": {},
    },
    {
        **SLICES[3],
        "id": "no-media",
        "media_url": None,
        "created_at": "2026-11-15T00:00:04Z",
        "extraction": {},
    },
]


def window_reply(request):
    """The production window PATCH contract against the 12 s fixture."""
    data = json.loads(request.request.post_data)
    start, end = data["target_in"], data["target_out"]
    if start >= end:
        request.fulfill(status=422, json={"detail": "target_out must exceed target_in"})
    elif end > 12:
        request.fulfill(
            status=422,
            json={"detail": "target_out must not exceed source duration (12s)"},
        )
    else:
        sid = request.request.url.rsplit("/", 2)[-2]
        request.fulfill(json={"id": sid, "target_in": start, "target_out": end})


def attach(
    page, scenario="normal", run_state=None, receipts=None, hold=None, source_rows=None
):
    errors, mutations = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on(
        "console",
        lambda message: (
            errors.append(message.text) if message.type == "error" else None
        ),
    )
    saved = []
    if run_state is None:
        run_state = {"run": None}

    def route(request):
        url = urlsplit(request.request.url)
        path = url.path
        query = parse_qs(url.query)
        if "/api/" in path:
            if request.request.method != "GET":
                mutations.append(
                    (
                        path,
                        (request.request.post_data_buffer or b"").decode(
                            errors="replace"
                        ),
                    )
                )
            if path.endswith("/profiles"):
                request.fulfill(json=PROFILES)
            elif path.endswith("/settings"):
                request.fulfill(
                    json={
                        "scoring_available": False,
                        "transcription_model": "small",
                        "threshold": 0.65,
                    }
                )
            elif path.endswith("/runs/current"):
                request.fulfill(json=run_state)
            elif (
                path.endswith(("/runs", "/runs/files"))
                and request.request.method == "POST"
            ):
                filenames = []
                if path.endswith("/files"):
                    message = BytesParser(policy=default).parsebytes(
                        (
                            "Content-Type: "
                            + request.request.headers["content-type"]
                            + "\r\nMIME-Version: 1.0\r\n\r\n"
                        ).encode()
                        + request.request.post_data_buffer
                    )
                    parts = list(message.iter_parts())
                    fields = {
                        part.get_param(
                            "name", header="content-disposition"
                        ): part.get_payload(decode=True).decode()
                        for part in parts
                        if not part.get_filename()
                    }
                    filenames = [
                        part.get_filename() for part in parts if part.get_filename()
                    ]
                    data = {
                        **json.loads(fields["settings_json"]),
                        "attempt_key": fields["attempt_key"],
                    }
                else:
                    data = json.loads(request.request.post_data)
                if receipts is not None:
                    receipts.append({"path": path, "data": data, "files": filenames})
                if scenario == "reject":
                    request.fulfill(
                        status=409,
                        json={
                            "detail": "Scoring credentials are missing; choose offline scoring"
                        },
                    )
                    return
                run_state["run"] = {
                    "id": data["attempt_key"],
                    "profile": data["profile"],
                    "options": data,
                    "status": "active",
                    "stage": "scoring",
                    "stop_requested": False,
                    "detail": "",
                    "duplicate_error": "",
                    "items": [
                        {
                            "request": "Synthetic source",
                            "source_id": "source",
                            "state": "active",
                            "stage": "scoring",
                            "error": "",
                        }
                    ],
                }
                if scenario == "response-loss":
                    request.abort()
                else:
                    request.fulfill(json=run_state["run"])
            elif "/runs/" in path and run_state["run"]:
                if path.endswith("/stop"):
                    run_state["run"]["stop_requested"] = True
                if path.endswith("/retry"):
                    data = json.loads(request.request.post_data)
                    if receipts is not None:
                        receipts.append({"path": path, "data": data, "files": []})
                    run_state["run"] = {
                        **run_state["run"],
                        "id": data["attempt_key"],
                        "status": "active",
                        "stage": "scoring",
                    }
                request.fulfill(json=run_state["run"])
            elif path.endswith("/window") and request.request.method == "PATCH":
                if hold is not None:
                    hold.append(request)
                else:
                    window_reply(request)
            elif path.endswith("/manual"):
                manual = {
                    **SLICES[0],
                    "id": "saved-manual",
                    "status": "reviewed",
                    "created_at": "2026-10-22T00:10:00Z",
                }
                saved.append(manual)
                request.fulfill(json=manual)
            elif path.endswith("/sources"):
                rows = SOURCES if source_rows is None else source_rows
                request.fulfill(json=[] if scenario == "empty" else rows)
            elif path.endswith("/delete") and source_rows is not None:
                source_id = path.split("/")[-2]
                source_rows[:] = [row for row in source_rows if row["id"] != source_id]
                request.fulfill(json={"id": source_id, "deleted": True})
            elif "/sources/" in path and request.request.method == "GET":
                request.fulfill(
                    status=503 if scenario == "source-error" else 200,
                    json={
                        "detail": "Synthetic source read failure",
                        "transcript": "Long transcript text " * 1000,
                        "transcription_state": "complete",
                        "words": [],
                    },
                )
            elif path.endswith("/slices"):
                rows = (
                    []
                    if scenario == "empty" or query.get("profile", [""])[0] == "other"
                    else BOUNDARY_SLICES
                    if scenario == "boundaries"
                    else SLICES + saved
                )
                rows = [
                    s
                    for s in rows
                    if all(
                        not query.get(k) or s[field] == query[k][0]
                        for k, field in [
                            ("source", "source_id"),
                            ("kind", "origin"),
                            ("status", "status"),
                        ]
                    )
                ]
                request.fulfill(json=rows)
            else:
                request.fulfill(status=404, json={"detail": "fixture unavailable"})
            return
        if path.endswith("source.mp4"):
            data = (ROOT / "tests/fixtures/workspace/source.mp4").read_bytes()
            request.fulfill(
                body=data, content_type="video/mp4", headers={"Accept-Ranges": "bytes"}
            )
            return
        name = path.rsplit("/", 1)[-1]
        file = STATIC / (
            "media.html"
            if name in {"sources", "media"}
            else "index.html"
            if not name
            else name
        )
        if name == "slate.css":
            file = ROOT / "ricesuite/shell/slate.css"
        if not file.is_file():
            request.fulfill(status=404, body="fixture unavailable")
            return
        request.fulfill(
            body=file.read_bytes(),
            content_type=mimetypes.guess_type(file.name)[0]
            or "application/octet-stream",
        )

    page.route("**/*", route)
    return errors, mutations


def assert_no_overflow(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
        page.evaluate(
            "({width:innerWidth, scroll:document.documentElement.scrollWidth})"
        )
    )


STYLE_CHECK = "() => {\n const resolve = token => {\n   const e=document.createElement('span'); e.style.color=`var(${token})`;\n   document.body.append(e); const result=getComputedStyle(e).color; e.remove(); return result;\n };\n const checks = [\n   ['body','backgroundColor','--midground'], ['body','color','--text'],\n   ['.topbar','backgroundColor','--backdrop'],\n   ['#sourceLibrary','backgroundColor','--interior'], ['.media-row','borderTopColor','--hairline'],\n   ['#sourceRequests','backgroundColor','--interior'], ['#sourceRequests','color','--text'],\n   ['#sourceRequests','borderTopColor','--control-line'],\n   ['#manualStart','backgroundColor','--interior'], ['#manualStart','color','--text'],\n   ['#manualStart','borderTopColor','--control-line'],\n   ['.source-transcript','backgroundColor','--interior'], ['.source-transcript','color','--muted'],\n   ['.source-transcript','borderTopColor','--hairline'],\n   ['.source-player','backgroundColor','--backdrop'], ['.source-inspector .title','color','--rice']\n ];\n const mismatches=[];\n for (const [selector,property,token] of checks) {\n   const value=getComputedStyle(document.querySelector(selector))[property], wanted=resolve(token);\n   if(value!==wanted) mismatches.push({selector,property,token,value,wanted});\n }\n const target=matchMedia('(pointer: coarse)').matches?44:36;\n const elements=[...document.querySelectorAll('button,select,input,textarea,summary,.nav-link')];\n const small=[];\n for (const element of elements) {\n   let e=element.type==='checkbox'?element.closest('label'):element;\n   if(!e || !e.getClientRects().length || !e.checkVisibility()) continue;\n   const r=e.getBoundingClientRect();\n   if(r.height<target-.1 || r.width<target-.1) small.push({tag:e.tagName,id:e.id,text:e.textContent.slice(0,60),width:r.width,height:r.height,target});\n }\n return {mismatches,small,checks:checks.length,target,controls:elements.length};\n}"


def assert_source_styles(page):
    styles = page.evaluate(STYLE_CHECK)
    assert not styles["mismatches"], styles
    assert not styles["small"], styles
    return styles


TARGET_CHECK = "() => { const target=matchMedia('(pointer: coarse)').matches?44:36; return [...document.querySelectorAll('button,select,input,textarea,summary,.nav-link')].map(e => e.type==='checkbox'?e.closest('label'):e).filter(e => e && e.getClientRects().length && e.checkVisibility()).map(e => e.getBoundingClientRect().toJSON()).filter(r => r.height<target-.1 || r.width<target-.1); }"


def assert_intake_and_detail_styles(page):
    """Check the full source on both layouts, and visible intake on the library."""
    styles = assert_source_styles(page)
    narrow = page.viewport_size["width"] < 900
    if narrow:
        page.get_by_role("button", name="Back to sources").click()
    page.locator("#intakeToggle").click()
    assert page.locator("#sourceRequests").is_visible()
    page.get_by_text("Advanced settings", exact=True).click()
    assert page.evaluate(TARGET_CHECK) == [], page.evaluate(TARGET_CHECK)
    page.get_by_text("Advanced settings", exact=True).click()
    page.locator("#intakeToggle").click()
    if narrow:
        page.get_by_role("button", name="Open source").first.click()
        page.locator("#manualStart").wait_for()
    return styles


def check_review_repairs(browser, result):
    # Contracts/MEDIUM: exercise a real unbroken filename, not just spaced prose.
    title = SOURCES[0]["title"]
    try:
        SOURCES[0]["title"] = "local_filename_without_spaces_" + "x" * 190
        for width in (390, 900):
            page = browser.new_page(viewport={"width": width, "height": 844})
            errors, _ = attach(page)
            page.goto("http://127.0.0.1:8966/sources")
            page.get_by_role("button", name="Open source").first.wait_for()
            assert_no_overflow(page)
            page.get_by_role("button", name="Open source").first.click()
            page.locator("#manualStart").wait_for()
            assert_no_overflow(page)
            assert not errors, errors
            page.close()
    finally:
        SOURCES[0]["title"] = title
    # Contracts + skeptic/MEDIUM: completion must preserve the actual editor node.
    page = browser.new_page()
    errors, _ = attach(page)
    page.goto("http://127.0.0.1:8966/sources")
    page.get_by_role("button", name="Open source").first.click()
    page.locator("#manualStart").fill("2.75")
    page.locator("#manualEnd").fill("7.25")
    page.wait_for_function("document.querySelector('video').readyState >= 2")
    page.evaluate(
        "window.originalInspectionVideo = document.querySelector('video'); originalInspectionVideo.currentTime=6"
    )
    page.locator("#manualStart").focus()
    page.evaluate("wsBatchFinished()")
    assert page.evaluate(
        "document.querySelector('video') === window.originalInspectionVideo"
    )
    assert page.locator("#manualStart").input_value() == "2.75"
    assert page.locator("#manualEnd").input_value() == "7.25"
    assert page.locator("video").evaluate("v => v.currentTime") == 6
    assert page.locator("#manualStart").evaluate("e => e === document.activeElement")
    assert not errors, errors
    page.close()
    # Skeptic/MEDIUM: initial source-filter options may predate the import.
    sources = list(SOURCES)
    SOURCES.clear()
    page = browser.new_page()
    try:
        errors, _ = attach(page)
        page.goto("http://127.0.0.1:8966/")
        page.locator(".card").first.wait_for()
        assert page.locator("#sourceFilter option").count() == 1
        SOURCES.extend(sources)
        page.evaluate("wsBatchFinished()")
        assert page.locator("#sourceFilter option").count() == 3
        page.locator("#sourceFilter").select_option("source")
        page.evaluate("wsBatchFinished()")
        assert page.locator("#sourceFilter").input_value() == "source"
        assert not errors, errors
    finally:
        if not SOURCES:
            SOURCES.extend(sources)
        page.close()
    result["scenarios"].extend(
        [
            "unbroken-filename-overflow",
            "completion-preserves-interval-playhead-focus",
            "source-filter-refresh-preserves-choice",
        ]
    )


def _boundary_page(browser, width=1366, height=900, hold=None):
    page = browser.new_page(viewport={"width": width, "height": height})
    errors, mutations = attach(page, "boundaries", hold=hold)
    page.goto("http://127.0.0.1:8966/?status=")
    page.locator('[data-slice-id="ctx-start"] video').wait_for()
    page.wait_for_function(
        "[...document.querySelectorAll('video')].every(v => v.readyState >= 2)"
    )
    return page, errors, mutations


def _card(page, sid):
    return page.locator(f'[data-slice-id="{sid}"]')


def _windows(mutations):
    return [json.loads(body) for path, body in mutations if path.endswith("/window")]


def check_review_boundary_controls(browser, result):
    """SPEC §14.3: real playback, marks and context on the production Review page."""
    page, errors, mutations = _boundary_page(browser)
    # Context preview clamps to the media start and stops 10 s after the end.
    card = _card(page, "ctx-start")
    video = card.locator("video")
    video.evaluate("v => { window.ctxVideo = v; v.muted = true; v.playbackRate = 4; }")
    card.get_by_role("button", name="Preview ±10s").click()
    assert video.evaluate("v => !v.paused && v.currentTime < 1"), video.evaluate(
        "v => v.currentTime"
    )
    page.wait_for_function("window.ctxVideo.paused", timeout=10000)
    stopped = video.evaluate("v => ({t: v.currentTime, ended: v.ended})")
    assert 11.5 <= stopped["t"] < 11.85 and not stopped["ended"], stopped
    assert "context preview ended" in card.locator(".card-msg").inner_text()
    # The other edge clamps to the media end.
    end_card = _card(page, "ctx-end")
    end_video = end_card.locator("video")
    end_video.evaluate(
        "v => { window.endVideo = v; v.muted = true; v.playbackRate = 4; }"
    )
    end_card.get_by_role("button", name="Preview ±10s").click()
    assert end_video.evaluate("v => v.currentTime < 1")
    page.wait_for_function("window.endVideo.paused", timeout=10000)
    assert end_video.evaluate("v => v.currentTime") >= 11.9
    assert _windows(mutations) == []  # context preview never writes
    assert card.locator("input").nth(0).input_value() == "1"
    assert card.locator("input").nth(1).input_value() == "1.5"
    result["scenarios"].append("review-context-preview-clamp-stop")

    assert not errors, errors
    page.close()

    # Visual-review regressions: visible fields can differ after a failed save.
    page, errors, mutations = _boundary_page(browser)
    card = _card(page, "ctx-start")
    video = card.locator("video")
    video.evaluate(
        "v => { window.editedContextVideo = v; v.muted = true; v.playbackRate = 4; }"
    )
    card.locator("input").nth(1).fill("2")
    card.locator("input").nth(1).press("Enter")
    page.wait_for_function(
        "document.querySelector('[data-slice-id=ctx-start] .win').textContent === 'selected 1–2s'"
    )
    writes_before_preview = len(_windows(mutations))
    # Explicit interval playback seeks the existing player back to the visible
    # start and stops at its visible end, without a PATCH or media reload.
    video.evaluate("v => { v.currentTime = 5; v.playbackRate = 1; }")
    page.wait_for_function(
        "window.editedContextVideo.currentTime === 5 && !window.editedContextVideo.seeking"
    )
    src = video.evaluate("v => v.currentSrc")
    card.get_by_role("button", name="Preview window", exact=True).click()
    page.wait_for_function(
        "document.querySelector('[data-slice-id=ctx-start] .card-msg').textContent.includes('previewing window 1–2s')"
    )
    assert video.evaluate("v => !v.paused && v.currentTime >= 1 && v.currentTime < 1.6")
    page.wait_for_function("window.editedContextVideo.paused", timeout=5000)
    assert 2 <= video.evaluate("v => v.currentTime") < 2.3
    assert video.evaluate("v => v.currentSrc") == src
    assert len(_windows(mutations)) == writes_before_preview
    labels = card.locator(".window-edit > button").all_text_contents()
    assert labels == ["Reset bounds", "Preview window", "Preview ±10s"], labels
    result["scenarios"].append("review-window-preview-seek-stop")
    video.evaluate("v => { v.playbackRate = 4; }")
    card.evaluate(
        "c => { const inputs = c.querySelectorAll('input'); inputs[0].value = '0.5'; inputs[1].value = '1'; }"
    )
    card.get_by_role("button", name="Preview ±10s").click()
    page.wait_for_function(
        "document.querySelector('[data-slice-id=ctx-start] .card-msg').textContent.includes('previewing context 0–11s')"
    )
    assert "previewing context 0–11s" in card.locator(".card-msg").inner_text()
    page.wait_for_function("window.editedContextVideo.paused", timeout=10000)
    t = video.evaluate("v => v.currentTime")
    assert 11 <= t < 11.4, t  # the initial interval would stop at 11.5
    assert len(_windows(mutations)) == writes_before_preview
    result["scenarios"].append("review-context-follows-visible-edits")

    before = video.evaluate(
        "v => ({t: v.currentTime, src: v.currentSrc, paused: v.paused})"
    )
    status = card.get_attribute("data-status")
    card.get_by_role("button", name="Reset bounds", exact=True).click()
    page.wait_for_function(
        "document.querySelector('[data-slice-id=ctx-start] .card-msg').textContent === 'window saved'"
    )
    assert _windows(mutations)[-1] == {"target_in": 1, "target_out": 1.5}
    assert card.locator("input").nth(0).input_value() == "1"
    assert card.locator("input").nth(1).input_value() == "1.5"
    assert card.get_attribute("data-status") == status
    assert card.get_by_role("button", name="Reset status", exact=True).count() == 1
    assert (
        video.evaluate("v => ({t: v.currentTime, src: v.currentSrc, paused: v.paused})")
        == before
    )
    assert not errors, errors
    page.close()
    result["scenarios"].append("review-reset-original-bounds")

    # Marks save immediately; the same element keeps its playhead and play state.
    page, errors, mutations = _boundary_page(browser)
    card = _card(page, "ctx-start")
    video = card.locator("video")
    video.evaluate("v => { window.ctxVideo = v; v.muted = true; }")
    video.evaluate("v => { v.currentTime = 6; }")  # native seek past the saved end
    page.wait_for_function(
        "window.ctxVideo.currentTime === 6 && !window.ctxVideo.seeking"
    )
    card.get_by_role("button", name="Mark end").click()
    page.wait_for_function(
        "document.querySelector('[data-slice-id=ctx-start] .card-msg').textContent === 'window saved'"
    )
    assert _windows(mutations)[-1] == {"target_in": 1, "target_out": 6}
    assert video.evaluate(
        "v => v.paused && v.currentTime === 6 && v === window.ctxVideo"
    )
    assert card.locator(".win").inner_text() == "selected 1–6s"
    video.evaluate("async v => { v.currentTime = 2.5; await v.play(); }")
    page.wait_for_function("window.ctxVideo.currentTime > 2.6")
    src = video.evaluate("v => v.currentSrc")
    card.get_by_role("button", name="Mark start").click()
    page.wait_for_function(
        "document.querySelector('[data-slice-id=ctx-start] .win').textContent !== 'selected 1–6s'"
    )
    start = _windows(mutations)[-1]["target_in"]
    assert 2.6 < start < 4 and _windows(mutations)[-1]["target_out"] == 6
    state = video.evaluate(
        "v => ({same: v === window.ctxVideo, src: v.currentSrc, paused: v.paused, t: v.currentTime})"
    )
    assert state["same"] and state["src"] == src and not state["paused"], state
    assert state["t"] >= start, state
    result["scenarios"].append("review-marks-preserve-playback")
    # Ordinary playback stops at the newly saved end, with no media reload.
    page.wait_for_function("window.ctxVideo.paused", timeout=10000)
    t = video.evaluate("v => v.currentTime")
    assert 6 <= t < 6.35, t
    assert video.evaluate("v => v.currentSrc").endswith("#t=1")
    result["scenarios"].append("review-saved-interval-stop")

    # Mark end during playback saves and keeps playing past the new end.
    video.evaluate("async v => { v.currentTime = 3; await v.play(); }")
    page.wait_for_function("window.ctxVideo.currentTime > 3.3")
    before = card.locator(".win").inner_text()
    card.get_by_role("button", name="Mark end").click()
    page.wait_for_function(
        "before => document.querySelector('[data-slice-id=ctx-start] .win').textContent !== before",
        arg=before,
    )
    end = _windows(mutations)[-1]["target_out"]
    page.wait_for_timeout(400)
    state = video.evaluate(
        "v => ({paused: v.paused, t: v.currentTime, same: v === window.ctxVideo})"
    )
    assert state["same"] and not state["paused"] and state["t"] > end + 0.2, (
        end,
        state,
    )
    assert card.locator(".badge.edited").inner_text() == "edited by hand"
    video.evaluate("v => v.pause()")

    # Refused mark: playhead before the saved start.
    video.evaluate("v => { v.currentTime = 0.5; }")
    page.wait_for_function(
        "window.ctxVideo.currentTime === 0.5 && !window.ctxVideo.seeking"
    )
    saved_label = card.locator(".win").inner_text()
    card.get_by_role("button", name="Mark end").click()
    card.get_by_text("target_out must exceed target_in").wait_for()
    assert card.locator("input").nth(1).input_value() == "0.5"
    assert card.locator(".win").inner_text() == saved_label
    # A typed value past the source is refused with the duration named.
    card.locator("input").nth(1).fill("20")
    card.locator("input").nth(1).press("Enter")
    card.get_by_text("target_out must not exceed source duration (12s)").wait_for()
    assert card.locator("input").nth(1).input_value() == "20"
    assert card.locator(".win").inner_text() == saved_label
    result["scenarios"].append("review-mark-validation")

    # Actual method names and the persistent needs-review flag.
    assert (
        _card(page, "ctx-start").locator(".badge.method").inner_text()
        == "full-transcript discovery + boundary refinement"
    )
    assert _card(page, "ctx-start").locator(".badge.needs-review").count() == 0
    flag = _card(page, "ctx-end").locator(".badge.needs-review").inner_text()
    assert flag == "unrefined · needs review (refiner needed more context)", flag
    assert _card(page, "terminal").locator(".badge.method").count() == 0
    # Only the two deliberate refusals reach the console.
    assert len(errors) == 2 and all("422" in e for e in errors), errors
    page.close()
    result["scenarios"].append("review-method-labels")

    # Pending writes block repeats and handoff; terminal and missing media refuse marks.
    held = []
    page, errors, mutations = _boundary_page(browser, hold=held)
    card = _card(page, "ctx-start")
    card.locator("video").evaluate("v => { v.currentTime = 1.2; }")
    page.wait_for_function(
        "document.querySelector('[data-slice-id=ctx-start] video').currentTime === 1.2"
    )
    card.get_by_role("button", name="Mark start").click()
    page.wait_for_function(
        "document.querySelector('[data-slice-id=ctx-start] .mark-start').disabled"
    )
    assert card.get_by_role("button", name="Mark end").is_disabled()
    assert card.get_by_role("button", name="Select").is_disabled()
    assert page.locator("#handoffBtn").is_disabled()
    card.get_by_role("button", name="Mark start").click(force=True)
    assert len(_windows(mutations)) == 1 and len(held) == 1
    window_reply(held.pop())
    page.wait_for_function(
        "!document.querySelector('[data-slice-id=ctx-start] .mark-start').disabled"
    )
    assert len(_windows(mutations)) == 1
    for sid in ("terminal", "no-media"):
        other = _card(page, sid)
        assert other.get_by_role("button", name="Mark start").is_disabled()
        assert other.get_by_role("button", name="Mark end").is_disabled()
    assert (
        not _card(page, "terminal")
        .get_by_role("button", name="Preview ±10s")
        .is_disabled()
    )
    assert (
        _card(page, "no-media").get_by_role("button", name="Preview ±10s").is_disabled()
    )
    assert not errors, errors
    page.close()
    result["scenarios"].append("review-boundary-pending-terminal")

    # Keyboard use and responsive placement at the narrowest and wide layouts.
    for width in (320, 390, 900, 1366):
        page, errors, mutations = _boundary_page(browser, width=width, height=900)
        assert_no_overflow(page)
        card = _card(page, "ctx-start")
        boxes = card.evaluate("""c => {
          const r = e => e.getBoundingClientRect().toJSON();
          const [i, o] = c.querySelectorAll('.window-edit input');
          return {card: r(c), in: r(i), out: r(o), start: r(c.querySelector('.mark-start')), end: r(c.querySelector('.mark-end')), reset: r(c.querySelector('.reset-bounds')), preview: r(c.querySelector('.window-preview')), ctx: r(c.querySelector('.context-preview')), video: r(c.querySelector('video')), controls: c.querySelector('video').controls};
        }""")
        for name in ("start", "end", "reset", "preview", "ctx"):
            box = boxes[name]
            assert (
                box["height"] >= 36
                and box["left"] >= boxes["card"]["left"]
                and box["right"] <= boxes["card"]["right"] + 0.5
            ), (width, name, boxes)
        assert (
            abs(boxes["start"]["top"] - boxes["in"]["top"]) < 12
            and boxes["start"]["left"] > boxes["in"]["left"]
        ), boxes
        assert (
            abs(boxes["end"]["top"] - boxes["out"]["top"]) < 12
            and boxes["end"]["left"] > boxes["out"]["left"]
        ), boxes
        assert boxes["controls"]
        if width == 1366:
            card.locator("video").evaluate("v => { v.currentTime = 1.25; }")
            page.wait_for_function(
                "document.querySelector('[data-slice-id=ctx-start] video').currentTime === 1.25"
            )
            card.locator("input").nth(0).focus()
            page.keyboard.press("Tab")
            assert card.locator(".mark-start").evaluate(
                "e => e === document.activeElement"
            )
            assert (
                card.locator(".mark-start").evaluate(
                    "e => getComputedStyle(e).outlineStyle"
                )
                != "none"
            )
            page.keyboard.press("Enter")
            page.wait_for_function(
                "document.querySelector('[data-slice-id=ctx-start] .card-msg').textContent === 'window saved'"
            )
            assert _windows(mutations)[-1] == {"target_in": 1.25, "target_out": 1.5}
            assert card.locator(".mark-start").evaluate(
                "e => e === document.activeElement"
            )
        assert not errors, errors
        page.close()
    result["scenarios"].append("review-boundary-keyboard-geometry")


def check_primary_actions(browser, result):
    for mode in ("picker", "drop", "add-score", "score-sources", "duplicates"):
        state, receipts = {"run": None}, []
        page = browser.new_page(viewport={"width": 1024, "height": 768})
        page.set_default_timeout(5000)
        errors, _ = attach(page, run_state=state, receipts=receipts)
        page.goto("http://127.0.0.1:8966/sources")
        page.locator("#workspaceProfile option").first.wait_for(state="attached")
        page.locator("#intakeToggle").click()
        page.get_by_text("Advanced settings", exact=True).click()
        page.locator("#transcriptionModel").fill("tiny")
        page.locator("#duplicateThreshold").fill("0.72")
        page.locator("#offlineScore").check()
        if mode == "picker":
            page.locator("#sourceFiles").set_input_files(
                ROOT / "tests/fixtures/workspace/source.mp4"
            )
            page.locator("#addOnly").click()
        elif mode == "drop":
            page.evaluate(
                """() => {const transfer = new DataTransfer(); transfer.items.add(new File(['synthetic'], 'dropped.mp4', {type:'video/mp4'})); document.querySelector('#fileDrop').dispatchEvent(new DragEvent('drop', {dataTransfer:transfer,bubbles:true,cancelable:true}));}"""
            )
            page.locator("#addScore").click()
        elif mode == "add-score":
            page.locator("#sourceRequests").fill(
                "https://www.youtube.com/watch?v=fixture\n/fixture/local.mp4"
            )
            page.locator("#addScore").click()
        elif mode == "score-sources":
            page.locator("#sourceLibrary input[type=checkbox]").first.check()
            page.locator("#intakeToggle").click()
            assert page.locator("#offlineScoreMode").is_visible()
            page.locator("#scoreSources").click()
            assert "Offline scoring" in page.locator(".source-run-summary").inner_text()
        else:
            page.locator("#scoringModel").fill("irrelevant-for-duplicates")
            page.locator("#intakeToggle").click()
            page.locator("#checkDuplicates").click()
        page.locator("#batchStrip strong").wait_for()
        assert len(receipts) == 1, (mode, receipts)
        receipt, data = receipts[0], receipts[0]["data"]
        assert (
            data["profile"] == "fixture"
            and data["transcription_model"] == "tiny"
            and data["threshold"] == 0.72
            and data["offline"]
        )
        assert data["score"] == (mode in {"drop", "add-score", "score-sources"})
        assert data["duplicates_only"] == (mode == "duplicates")
        if mode in {"picker", "drop"}:
            assert receipt["path"] == "/api/runs/files"
            assert receipt["files"] == (
                ["source.mp4"] if mode == "picker" else ["dropped.mp4"]
            )
        if mode == "add-score":
            assert data["requests"] == [
                "https://www.youtube.com/watch?v=fixture",
                "/fixture/local.mp4",
            ]
        if mode == "score-sources":
            assert data["source_ids"] == ["source"]
        # Skeptic/MEDIUM: expanded details and focused summary survive real polling.
        page.locator("#batchStrip summary").click()
        page.wait_for_timeout(950)
        assert page.locator("#batchStrip details").evaluate("e => e.open")
        assert page.locator("#batchStrip summary").evaluate(
            "e => e === document.activeElement"
        )
        if mode == "score-sources":
            state["run"] = {
                **state["run"],
                "status": "complete",
                "stage": "complete",
                "items": [
                    {
                        "source_id": "source",
                        "request": "Synthetic source",
                        "state": "failed",
                        "stage": "scoring",
                        "error": "Synthetic score failure",
                    }
                ],
            }
            page.get_by_role("button", name="Retry failed work").wait_for()
            page.locator("#workspaceProfile").select_option("other")
            page.get_by_role("button", name="Retry failed work").click()
            page.wait_for_function("workspaceRun.status === 'active'")
            assert len(receipts) == 2 and receipts[-1]["path"].endswith("/retry")
            assert set(receipts[-1]["data"]) == {"attempt_key"}
            assert "fixture" in page.locator(".source-run-summary").inner_text()
        if mode == "picker":
            state["run"]["status"] = "complete"
            page.wait_for_function("workspaceRun.status === 'complete'")
            page.locator("#sourceRequests").fill("/fixture/next.mp4")
            assert page.locator("#clearSourceFiles").is_hidden()
            assert page.locator("#sourceRequests").input_value() == "/fixture/next.mp4"
            assert page.locator("#sourceFiles").evaluate("e => e.files.length") == 0
            page.locator("#addOnly").click()
            page.wait_for_function("workspaceRun.status === 'active'")
            assert len(receipts) == 2 and receipts[-1]["path"] == "/api/runs"
            assert receipts[-1]["data"]["requests"] == ["/fixture/next.mp4"]
        assert not errors, (mode, errors)
        page.close()
    result["scenarios"].extend(
        [
            "file-picker-admission",
            "file-drop-admission",
            "add-and-score-settings",
            "selected-source-score",
            "on-demand-duplicates",
            "explicit-scoring-retry",
            "batch-details-focus-preserved",
            "clear-files-then-path-intake",
        ]
    )


ROW_SPAN = "sel => { const r=[...document.querySelectorAll(sel)].filter(e => e.getClientRects().length).map(e => e.getBoundingClientRect()); return Math.max(...r.map(b => b.bottom)) - Math.min(...r.map(b => b.top)); }"


def _open_source(browser, width, height, scenario="normal", receipts=None):
    page = browser.new_page(viewport={"width": width, "height": height})
    page.set_default_timeout(5000)
    errors, mutations = attach(page, scenario, receipts=receipts)
    page.goto("http://127.0.0.1:8966/sources")
    page.get_by_role("button", name="Open source").first.click()
    page.locator("#manualStart").wait_for()
    return page, errors, mutations


def _audit_review_header(browser):
    # CI runs this on Linux fonts, which are wider than macOS fonts.
    for width, height in [(1366, 768), (1920, 1080)]:
        page = browser.new_page(viewport={"width": width, "height": height})
        attach(page)
        page.goto("http://127.0.0.1:8966/")
        page.locator(".card").first.wait_for()
        # Kind/Source filters must not push Send selected onto its own row.
        span = page.evaluate(ROW_SPAN, ".filters > *")
        assert span < 50, (width, "filters wrap", span)
        assert page.locator("#handoffBtn").bounding_box()["x"] > width / 2
        page.close()
    for path in ("", "sources", "profiles.html"):
        page = browser.new_page(viewport={"width": 390, "height": 844})
        attach(page)
        page.goto("http://127.0.0.1:8966/" + path)
        position = page.locator(".topbar").evaluate("e => getComputedStyle(e).position")
        assert position == "static", (path, position)
        page.close()


def _audit_default_end(browser):
    # URL metadata durations are rounded; the player owns the real media length.
    duration = SOURCES[0]["duration_s"]
    try:
        SOURCES[0]["duration_s"] = 12.4
        page, errors, mutations = _open_source(browser, 1024, 768)
        page.wait_for_function("document.querySelector('video').readyState >= 1")
        page.locator("#manualStart").fill("10")
        page.get_by_role("button", name="Save manual segment").click()
        page.get_by_role("link", name="View in Review").wait_for(timeout=2000)
        body = json.loads([m for m in mutations if m[0].endswith("/manual")][0][1])
        assert body["target_out"] == 12, body
        assert not errors, errors
        page.close()
    finally:
        SOURCES[0]["duration_s"] = duration


def _audit_intake_clears(browser):
    for scenario in ("normal", "reject"):
        state, receipts = {"run": None}, []
        page = browser.new_page(viewport={"width": 1024, "height": 768})
        page.set_default_timeout(5000)
        attach(page, scenario, run_state=state, receipts=receipts)
        page.goto("http://127.0.0.1:8966/sources")
        page.locator("#workspaceProfile option").first.wait_for(state="attached")
        page.locator("#intakeToggle").click()
        page.locator("#sourceFiles").set_input_files(
            ROOT / "tests/fixtures/workspace/source.mp4"
        )
        page.locator("#addOnly").click()
        page.locator("#batchStrip p, #batchStrip strong").first.wait_for()
        page.wait_for_function("!workspaceBusy")
        kept = page.locator("#sourceFiles").evaluate("e => e.files.length")
        if scenario == "reject":
            # A refused batch keeps its input so the user can correct and resend.
            assert kept == 1 and page.evaluate("wsFiles.length") == 1
            page.close()
            continue
        assert kept == 0 and page.evaluate("wsFiles.length") == 0, "files kept"
        state["run"]["status"] = "complete"
        page.wait_for_function("workspaceRun.status === 'complete'")
        page.locator("#sourceRequests").fill("/fixture/next.mp4")
        page.locator("#addOnly").click()
        page.wait_for_function("workspaceRun.status === 'active'")
        assert receipts[-1]["path"] == "/api/runs", receipts[-1]
        assert page.locator("#sourceRequests").input_value() == "", "requests kept"
        page.close()


def _audit_segments_refresh(browser):
    page, errors, _ = _open_source(browser, 1024, 768)
    summary = page.locator(".source-segments")
    before = summary.inner_text().count("Manual / unscored")
    page.locator("#manualStart").fill("1")
    page.locator("#manualEnd").fill("2")
    page.get_by_role("button", name="Save manual segment").click()
    page.get_by_role("link", name="View in Review").wait_for()
    page.wait_for_function(
        "n => document.querySelector('.source-segments').innerText.split('Manual / unscored').length - 1 === n",
        arg=before + 1,
        timeout=2000,
    )
    assert not errors, errors
    page.close()


def _audit_laptop_fold(browser):
    page, errors, _ = _open_source(browser, 1366, 768)
    bottom = page.locator(".segment-form").bounding_box()
    assert bottom["y"] + bottom["height"] <= 768, bottom
    page.locator("#intakeToggle").click()
    assert page.locator("#sourceRequests").is_visible()
    assert_no_overflow(page)
    page.close()


def _audit_control_heights(browser):
    for width in (390, 1366):
        page, _, _ = _open_source(browser, width, 844)
        heights = page.evaluate(
            "[...document.querySelectorAll('.segment-form input, .segment-form button')].map(e => e.getBoundingClientRect().height)"
        )
        assert max(heights) - min(heights) < 0.5, (width, heights)
        if width < 900:
            page.get_by_role("button", name="Back to sources").click()
        page.locator("#intakeToggle").click()
        page.get_by_text("Advanced settings", exact=True).click()
        pair = [
            page.locator(s).bounding_box()["height"]
            for s in ("#duplicateThreshold", "#transcriptionModel")
        ]
        assert abs(pair[0] - pair[1]) < 0.5, (width, pair)
        page.close()


def _audit_mark_grouping(browser):
    page, _, _ = _open_source(browser, 390, 844)
    for field, mark in (("#manualStart", "Mark start"), ("#manualEnd", "Mark end")):
        button = page.get_by_role("button", name=mark, exact=True)
        assert page.locator(field).evaluate(
            "(e, b) => e.closest('.segment-field')?.contains(b) || false",
            button.element_handle(),
        ), mark
        a, b = page.locator(field).bounding_box(), button.bounding_box()
        assert abs((a["y"] + a["height"]) - (b["y"] + b["height"])) < 1, (mark, a, b)
    page.close()


def _audit_narrow_tools(browser):
    for width in (390, 900):
        page, _, _ = _open_source(browser, width, 844)
        tools = page.locator(".workspace-actions")
        assert tools.is_visible() == (width >= 900), (width, "tools")
        if width < 900:
            page.get_by_role("button", name="Back to sources").click()
            assert tools.is_visible()
        page.close()


def _audit_profiles_inset(browser):
    for width in (390, 1024):
        page = browser.new_page(viewport={"width": width, "height": 800})
        attach(page)
        page.goto("http://127.0.0.1:8966/profiles.html")
        insets = page.evaluate(
            "['.topbar', '.profile-list'].map(s => parseFloat(getComputedStyle(document.querySelector(s)).paddingLeft))"
        )
        assert insets[0] == insets[1] == (16 if width >= 900 else 8), (width, insets)
        page.close()


AUDIT_REPAIRS = {
    "review-header-rows": _audit_review_header,
    "manual-default-end-media-duration": _audit_default_end,
    "accepted-intake-clears-inputs": _audit_intake_clears,
    "manual-save-refreshes-segments": _audit_segments_refresh,
    "laptop-form-above-fold": _audit_laptop_fold,
    "workspace-control-heights": _audit_control_heights,
    "segment-mark-grouping": _audit_mark_grouping,
    "narrow-detail-hides-tools": _audit_narrow_tools,
    "profiles-inset-alignment": _audit_profiles_inset,
}


def check_audit_repairs(browser, result):
    # PR #97 audit repairs. Each scenario reports independently.
    failures = {}
    for name, audit in AUDIT_REPAIRS.items():
        try:
            audit(browser)
        except Exception as exc:  # noqa: BLE001 - report every failed repair
            failures[name] = f"{type(exc).__name__}: {exc}"[:300]
    assert not failures, json.dumps(failures, indent=2)
    result["scenarios"].extend(AUDIT_REPAIRS)


def check_sources_layout_refresh(browser, result, output):
    sources = [
        {
            **SOURCES[0],
            "id": f"source-{n}",
            "title": f"Session recording {n}",
            "ref": f"/synthetic/archive-{n}.mp4",
        }
        for n in range(60)
    ]
    state, receipts = {"run": None}, []
    page = browser.new_page(viewport={"width": 1366, "height": 768})
    page.set_default_timeout(5000)
    errors, _ = attach(page, run_state=state, receipts=receipts, source_rows=sources)
    page.goto("http://127.0.0.1:8966/sources")
    row = page.locator('[data-id="source-42"]')
    button = row.get_by_role("button")
    button.scroll_into_view_if_needed()
    row_top = row.bounding_box()["y"]
    library = page.locator("#list")
    assert library.evaluate("e => e.scrollTop") > 1000
    button.press("Enter")
    page.locator("#fullSourceVideo").wait_for()
    assert page.get_by_role("heading", name="Session recording 42").is_visible()
    assert page.evaluate("window.scrollY") == 0
    assert abs(row.bounding_box()["y"] - row_top) < 1
    assert page.locator("#manualStart").bounding_box()["y"] < 768

    filter_input = page.locator("#sourceFilter")
    row.get_by_role("checkbox").check()
    filter_input.fill("archive-13")
    page.get_by_role("button", name="Open source: Session recording 13").wait_for()
    assert page.locator(".media-row").count() == 1
    assert page.locator("#sourceSelection").inner_text() == "1 selected"
    assert page.get_by_role("heading", name="Session recording 42").is_visible()
    page.get_by_role("button", name="Score selected (1)").click()
    page.locator(".source-run-summary").get_by_text("Scoring", exact=True).wait_for()
    assert receipts[0]["data"]["source_ids"] == ["source-42"]

    page.locator("#intakeToggle").click()
    add = page.locator("#addScore").bounding_box()
    run = page.locator(".source-run-summary").bounding_box()
    assert run["x"] > add["x"] + add["width"] and add["y"] <= run["y"] + run["height"]
    page.locator("#sourceFiles").set_input_files(
        [
            {"name": name, "mimeType": "video/mp4", "buffer": b"fixture"}
            for name in ("sample-a.mp4", "sample-b.mp4")
        ]
    )
    assert page.locator("#sourceFilesLabel").inner_text() == "2 files selected"
    page.locator("#sourceRequests").fill("/fixture/other.mp4")
    page.locator("#addScore").click()
    page.get_by_text("Add files and URL/path entries as separate batches.").wait_for()
    assert len(receipts) == 1
    page.screenshot(path=str(output / "sources-intake-active.png"))
    page.locator("#clearSourceFiles").click()
    assert page.locator("#sourceRequests").input_value() == "/fixture/other.mp4"
    assert page.locator("#sourceFilesLabel").inner_text() == "or drop media here"
    page.locator("#intakeToggle").click()

    filter_input.clear()
    button.scroll_into_view_if_needed()
    page.locator("#manualStart").fill("2")
    button.focus()
    row_offset = row.bounding_box()["y"] - library.bounding_box()["y"]
    sources.insert(0, {**sources[0], "id": "inserted", "title": "New session"})
    state["run"].update(status="complete", stage="complete", stop_requested=True)
    state["run"]["items"][0].update(state="complete", stage="complete")
    next(source for source in sources if source["id"] == "source-42")["slice_count"] = 8
    page.locator('[data-id="inserted"]').wait_for(state="attached")
    refreshed_offset = row.bounding_box()["y"] - library.bounding_box()["y"]
    assert abs(refreshed_offset - row_offset) < 1, (row_offset, refreshed_offset)
    assert button.evaluate("e => document.activeElement === e")
    assert page.locator(".source-run-summary strong").inner_text() == "Complete"
    page.locator(".source-heading .media-facts").get_by_text(
        "8 segments", exact=False
    ).wait_for()
    assert page.locator("#manualStart").input_value() == "2"
    assert page.evaluate("window.scrollY") == 0
    assert not errors, errors
    page.screenshot(path=str(output / "sources-long-library.png"))
    page.locator("#scoreSources").click()
    page.locator(".source-run-summary").get_by_text("Scoring", exact=True).wait_for()
    review_link = page.get_by_role("link", name="Review this source")
    review_link.focus()
    next(source for source in sources if source["id"] == "source-42")["slice_count"] = 9
    state["run"].update(status="complete", stage="complete")
    state["run"]["items"][0].update(state="complete", stage="complete")
    page.locator(".source-heading .media-facts").get_by_text(
        "9 segments", exact=False
    ).wait_for()
    assert review_link.evaluate("e => document.activeElement === e")
    button.focus()
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_function("document.activeElement.id === 'sourceBack'")
    page.set_viewport_size({"width": 1024, "height": 768})
    page.wait_for_function(
        "document.activeElement.closest('[data-id=source-42]') !== null"
    )
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_function("document.activeElement.id === 'sourceBack'")
    page.locator("#sourceBack").click()
    assert button.evaluate("e => document.activeElement === e")
    assert 0 <= button.bounding_box()["y"] < 844
    page.close()

    state["run"].update(status="active", stage="scoring", stop_requested=False)
    state["run"]["items"][0].update(state="active", stage="scoring")
    page = browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True)
    page.set_default_timeout(5000)
    errors, mutations = attach(page, run_state=state, source_rows=sources)
    page.goto("http://127.0.0.1:8966/sources")
    page.locator(".source-run-summary").wait_for()
    button = page.get_by_role("button", name="Open source: Session recording 42")
    button.scroll_into_view_if_needed()
    previous_offset = button.bounding_box()["y"]
    assert page.evaluate("window.scrollY") > 1000
    button.click()
    page.locator("#fullSourceVideo").wait_for()
    assert page.locator("#batchStrip").is_visible()
    assert page.locator("#sourceBack").evaluate("e => document.activeElement === e")
    page.screenshot(path=str(output / "sources-narrow-progress.png"))
    page.locator("#batchStrip summary").click()
    assert (
        page.locator(".source-run-items").bounding_box()["width"]
        >= page.locator("#batchStrip").bounding_box()["width"] - 1
    )
    page.locator("#batchStrip summary").click()
    sources[:0] = [{**sources[0], "id": f"mobile-insert-{i}"} for i in range(20)]
    state["run"].update(status="complete", stage="complete")
    state["run"]["items"][0].update(state="complete", stage="complete")
    page.locator('[data-id="mobile-insert-19"]').wait_for(state="attached")
    page.get_by_role("button", name="Back to sources").click()
    assert button.evaluate("e => document.activeElement === e")
    assert abs(button.bounding_box()["y"] - previous_offset) <= 1

    button.click()
    page.get_by_role("heading", name="Source details", exact=True).wait_for()
    assert page.get_by_text("/synthetic/archive-42.mp4", exact=True).is_visible()
    page.get_by_role("button", name="Delete source…").click()
    assert not mutations
    page.get_by_role("button", name="Confirm delete").click()
    page.get_by_text("deleted Session recording 42").wait_for()
    assert page.locator("#sourceLibrary").is_visible()
    assert not button.count()
    assert [path for path, _ in mutations] == ["/api/sources/source-42/delete"]
    assert not errors, errors
    page.close()

    page = browser.new_page(viewport={"width": 1024, "height": 768})
    page.set_default_timeout(5000)
    deleted = False
    rows = [*SOURCES]
    _, mutations = attach(page, "source-error", source_rows=rows)

    def fail_delete_refresh(route):
        nonlocal deleted
        if route.request.url.endswith("/source/delete"):
            deleted = True
            route.fallback()
        elif deleted:
            route.fulfill(
                status=503, json={"detail": "Synthetic library refresh failure"}
            )
        else:
            route.fallback()

    page.route("**/api/sources", fail_delete_refresh)
    page.route("**/api/sources/source/delete", fail_delete_refresh)
    page.goto("http://127.0.0.1:8966/sources")
    row = page.locator('[data-id="source"]')
    row.get_by_role("checkbox").check()
    row.get_by_role("button").click()
    page.get_by_text("Synthetic source read failure", exact=True).wait_for()
    page.get_by_role("heading", name="Source details", exact=True).wait_for()
    page.get_by_role("button", name="Delete source…").click()
    page.get_by_role("button", name="Confirm delete").click()
    page.get_by_text("Failed to refresh sources: HTTP 503").wait_for()
    assert not row.count()
    assert page.locator("#sourceSelection").inner_text() == "0 selected"
    assert page.locator("#sourceFilter").evaluate("e => document.activeElement === e")
    assert [path for path, _ in mutations] == ["/api/sources/source/delete"]
    page.close()

    result["screenshots"].extend(
        str(output / filename)
        for filename in (
            "sources-intake-active.png",
            "sources-long-library.png",
            "sources-narrow-progress.png",
        )
    )
    result["scenarios"].extend(
        [
            "long-library-open-and-refresh",
            "library-filter-preserves-scoring-selection",
            "intake-progress-alignment-and-file-feedback",
            "narrow-back-restores-focus-and-scroll",
            "source-details-confirmed-delete",
        ]
    )


def check_source_cleanup_and_scroll(browser, result, output):
    sources = [
        {
            **SOURCES[0],
            "id": f"source-{n}",
            "title": f"Source {n}",
            "ref": f"/fixture/source-{n}",
        }
        for n in range(30)
    ]
    page = browser.new_page(viewport={"width": 1366, "height": 768})
    page.set_default_timeout(5000)
    errors, mutations = attach(page, source_rows=sources)
    page.goto("http://127.0.0.1:8966/sources")
    first = page.get_by_role("button", name="Open source: Source 0", exact=True)
    first.click()
    page.locator("#fullSourceVideo").wait_for()
    pane = page.locator("#sourceInspector")
    listing = page.locator("#list")
    initial_scroll = listing.evaluate("e => e.scrollTop")
    headings = [
        page.get_by_role("heading", name="Full transcript", exact=False),
        page.get_by_role("heading", name="Segments · fixture", exact=True),
        page.get_by_role("heading", name="Source details", exact=True),
    ]
    positions = [heading.bounding_box()["y"] for heading in headings]
    assert positions[0] < positions[1] < positions[2]
    assert pane.locator("details").count() == 0
    assert page.locator(".source-transcript").is_visible()
    assert page.get_by_role("link", name="Review this source").is_visible()
    assert page.get_by_role("button", name="Delete source…").is_visible()
    pane.focus()
    pane.press("End")
    page.wait_for_function("""() => {
      const pane = document.getElementById('sourceInspector');
      return pane.scrollTop > 200 && pane.scrollHeight - pane.scrollTop - pane.clientHeight < 2;
    }""")
    assert page.evaluate("window.scrollY") == 0
    assert listing.evaluate("e => e.scrollTop") == initial_scroll
    page.screenshot(path=str(output / "sources-details-scroll.png"))

    delete_selected = page.get_by_role("button", name="Delete selected", exact=True)
    assert delete_selected.is_disabled()
    assert page.get_by_role("button", name="Delete all", exact=True).is_visible()
    for index in (0, 1):
        page.get_by_role(
            "checkbox", name=f"Select source: Source {index}", exact=True
        ).check()
    page.locator("#sourceFilter").fill("/fixture/source-10")
    assert page.locator(".media-row").count() == 1
    assert page.locator("#sourceSelection").inner_text() == "2 selected"
    page.once("dialog", lambda dialog: dialog.dismiss())
    delete_selected.click()
    assert not mutations
    messages = []

    def confirm(dialog):
        messages.append(dialog.message)
        dialog.accept()

    page.once("dialog", confirm)
    delete_selected.click()
    page.get_by_text("Deleted 2 of 2 selected sources.", exact=True).wait_for()
    assert "hidden by the filter" in messages[0]
    assert [path for path, _ in mutations] == [
        "/api/sources/source-0/delete",
        "/api/sources/source-1/delete",
    ]
    assert page.locator("#sourceSelection").inner_text() == "0 selected"
    assert delete_selected.is_disabled()
    assert page.locator("#fullSourceVideo").count() == 0
    page.locator("#sourceFilter").clear()
    assert page.locator(".media-row").count() == 28
    assert not errors, errors
    page.close()

    page = browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True)
    errors, mobile_mutations = attach(page, source_rows=sources)
    page.goto("http://127.0.0.1:8966/sources")
    page.get_by_role("button", name="Open source: Source 2", exact=True).click()
    page.get_by_role("heading", name="Source details").scroll_into_view_if_needed()
    assert page.evaluate("window.scrollY") > 0
    assert page.locator("#sourceInspector details").count() == 0
    assert_no_overflow(page)
    page.get_by_role("button", name="Back to sources").click()
    page.get_by_role("checkbox", name="Select source: Source 3", exact=True).check()
    footer_button = page.get_by_role("button", name="Delete selected", exact=True)
    footer_button.scroll_into_view_if_needed()
    page.once("dialog", lambda dialog: dialog.accept())
    footer_button.press("Enter")
    feedback = page.get_by_text("Deleted 1 of 1 selected source.", exact=True)
    feedback.wait_for()
    assert feedback.evaluate("e => document.activeElement === e")
    feedback_box = feedback.bounding_box()
    assert 0 <= feedback_box["y"] and feedback_box["y"] + feedback_box["height"] <= 844
    assert [path for path, _ in mobile_mutations] == ["/api/sources/source-3/delete"]
    assert not errors, errors

    page.set_viewport_size({"width": 320, "height": 800})
    page.get_by_role("checkbox", name="Select source: Source 4", exact=True).check()
    page.route(
        "**/api/sources/source-4/delete", lambda route: route.fulfill(status=409)
    )
    page.route("**/api/sources", lambda route: route.fulfill(status=503))
    footer_button.scroll_into_view_if_needed()
    page.once("dialog", lambda dialog: dialog.accept())
    footer_button.press("Enter")
    feedback = page.get_by_text("Failed to refresh sources: HTTP 503", exact=False)
    feedback.wait_for()
    assert feedback.evaluate("e => document.activeElement === e")
    feedback_box = feedback.bounding_box()
    assert 0 <= feedback_box["y"] and feedback_box["y"] + feedback_box["height"] <= 800
    assert page.locator("#sourceSelection").inner_text() == "1 selected"
    page.close()
    result["scenarios"].extend(
        (
            "delete-selected-includes-filtered-rows",
            "source-inspector-scrolls-through-visible-sections",
        )
    )
    result["screenshots"].append(str(output / "sources-details-scroll.png"))


def check(output: Path, channel: str | None = None):
    output.mkdir(parents=True, exist_ok=True)
    result = {"viewports": [], "scenarios": [], "screenshots": []}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, channel=channel)
        try:
            for width, height in VIEWPORTS:
                page = browser.new_page(viewport={"width": width, "height": height})
                errors, mutations = attach(page)
                page.goto("http://127.0.0.1:8966/sources")
                page.get_by_role("button", name="Open source").first.wait_for()
                assert_no_overflow(page)
                assert page.locator("#sourceInspector").is_visible() == (width >= 900)
                page.get_by_role("button", name="Open source").first.click()
                page.locator("#fullSourceVideo").wait_for()
                assert page.locator("#sourceLibrary").is_visible() == (width >= 900)
                geometry = page.evaluate("""() => {
                  const work=document.querySelector('.source-workspace'), lib=document.querySelector('#sourceLibrary'), player=document.querySelector('.source-player'), video=document.querySelector('video'), form=document.querySelector('.segment-form');
                  const css=getComputedStyle(work), v=getComputedStyle(video);
                  return {inset:parseFloat(css.paddingLeft),gap:parseFloat(css.columnGap),library:lib.getBoundingClientRect().width,player:player.getBoundingClientRect().toJSON(),form:form.getBoundingClientRect().toJSON(),fit:v.objectFit,body:getComputedStyle(document.body).fontSize,font:getComputedStyle(document.querySelector('.source-transcript')).fontFamily,controls:video.controls};
                }""")
                assert geometry["inset"] == (16 if width >= 900 else 8)
                assert (
                    geometry["gap"] == 16
                    and geometry["fit"] == "contain"
                    and geometry["controls"]
                )
                assert geometry["body"] == "15px" and geometry["font"].startswith(
                    "Arial"
                )
                assert geometry["form"]["y"] >= geometry["player"]["bottom"]
                if width >= 900:
                    assert 240 <= geometry["library"] <= 320
                    previous_library = min(max(240, width * 0.3), 360)
                    previous_height = min(
                        (width - 48 - previous_library) * 9 / 16, height * 0.56, 480
                    )
                    assert geometry["player"]["height"] > previous_height, geometry
                    assert geometry["form"]["bottom"] <= height, geometry
                else:
                    player_box = geometry["player"]
                    assert (
                        abs(player_box["width"] / player_box["height"] - 16 / 9) < 0.02
                    ), geometry
                assert_no_overflow(page)
                page.evaluate(
                    "document.documentElement.style.setProperty('--searcher-space','12px')"
                )
                assert page.locator(".source-workspace").evaluate(
                    "e => parseFloat(getComputedStyle(e).paddingLeft)"
                ) == (24 if width >= 900 else 12)
                assert (
                    page.locator(".source-workspace").evaluate(
                        "e => parseFloat(getComputedStyle(e).columnGap)"
                    )
                    == 24
                )
                page.evaluate(
                    "document.documentElement.style.removeProperty('--searcher-space')"
                )
                if width in {390, 1366}:
                    result.setdefault("styles", []).append(
                        assert_intake_and_detail_styles(page)
                    )
                    file = output / f"sources-{width}.png"
                    page.screenshot(path=str(file), full_page=True)
                    result["screenshots"].append(str(file))
                if width < 900:
                    page.get_by_role("button", name="Back to sources").click()
                    assert (
                        page.locator("#sourceLibrary").is_visible()
                        and not page.locator("#sourceInspector").is_visible()
                    )
                    page.get_by_role("button", name="Open source").first.click()
                if width == 1366:
                    page.wait_for_function(
                        "document.querySelector('video').readyState >= 2"
                    )
                    page.locator("video").evaluate(
                        "async v => {v.muted=true; v.currentTime=2; await v.play()}"
                    )
                    page.wait_for_function(
                        "document.querySelector('video').currentTime > 2.1"
                    )
                    page.get_by_role("button", name="Mark start", exact=True).click()
                    assert float(page.locator("#manualStart").input_value()) > 2
                    page.locator("video").evaluate("v => {v.pause(); v.currentTime=5}")
                    page.get_by_role("button", name="Mark end", exact=True).click()
                    assert float(page.locator("#manualEnd").input_value()) == 5
                    page.locator("#manualStart").fill("1")
                    page.locator("#manualEnd").fill("1.4")
                    page.get_by_role("button", name="Preview interval").click()
                    page.wait_for_function(
                        "document.querySelector('video').paused && document.querySelector('video').currentTime >= 1.4"
                    )
                    page.get_by_role("button", name="Save manual segment").click()
                    page.get_by_role("link", name="View in Review").wait_for()
                    assert len([m for m in mutations if m[0].endswith("/manual")]) == 1
                    page.get_by_role("link", name="View in Review").click()
                    page.locator(".card").wait_for()
                    assert page.locator("#kindFilter").input_value() == "manual"
                    assert page.locator("#statusFilter").input_value() == "reviewed"
                    assert page.locator(".score").first.inner_text() == "Manual"
                    assert (
                        page.locator("[data-revealed=true]").get_attribute(
                            "data-slice-id"
                        )
                        == "saved-manual"
                    )
                    assert page.locator(".badge.stale").count() == 0
                    result["scenarios"].extend(
                        [
                            "native-playback-seek",
                            "playhead-marks",
                            "interval-preview",
                            "manual-save-reveal",
                        ]
                    )
                page.goto("http://127.0.0.1:8966/")
                page.locator(".card").first.wait_for()
                assert page.locator("#statusFilter").input_value() == "candidate"
                assert page.locator("#kindFilter").input_value() == ""
                assert_no_overflow(page)
                card = page.locator(".card").first
                cols = page.locator("#list").evaluate(
                    "e => getComputedStyle(e).gridTemplateColumns.split(' ').length"
                )
                assert cols == (2 if width >= 900 else 1)
                content = card.locator(".card-content")
                inner = content.bounding_box()["width"]
                child_cols = content.evaluate(
                    "e => getComputedStyle(e).gridTemplateColumns.split(' ').map(parseFloat)"
                )
                assert len(child_cols) == (2 if inner >= 500 else 1)
                if len(child_cols) == 2:
                    assert abs(child_cols[0] / sum(child_cols) - 0.34) < 0.005
                page.locator("#statusFilter").select_option("")
                page.wait_for_function(
                    "n => document.querySelectorAll('.card').length === n",
                    arg=6 if width == 1366 else 5,
                )
                assert (
                    page.locator(".card").first.get_attribute("data-slice-id")
                    == "slice-0"
                )
                page.locator("#kindFilter").select_option("manual")
                page.wait_for_function(
                    "n => document.querySelectorAll('.card').length === n",
                    arg=2 if width == 1366 else 1,
                )
                assert "1 hidden by filters" in page.locator("#handoffBtn").inner_text()
                page.locator("#sourceFilter").select_option("missing")
                page.get_by_text("No slices to review here.").wait_for()
                page.locator("#profileSelect").focus()
                assert (
                    page.locator("#profileSelect").evaluate(
                        "e => getComputedStyle(e).outlineStyle"
                    )
                    != "none"
                )
                if width in {390, 1366}:
                    page.locator("#sourceFilter").select_option("")
                    page.locator("#kindFilter").select_option("")
                    page.locator(".card").first.wait_for()
                    file = output / f"review-{width}.png"
                    page.screenshot(path=str(file), full_page=True)
                    result["screenshots"].append(str(file))
                assert page.locator("button:visible").evaluate_all(
                    "nodes => nodes.every(e => e.getBoundingClientRect().height >= 36)"
                )
                assert not errors, errors
                result["viewports"].append(
                    {"width": width, "height": height, "geometry": geometry}
                )
                page.close()
            page = browser.new_page(
                viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True
            )
            errors, _ = attach(page, "empty")
            page.goto("http://127.0.0.1:8966/sources")
            page.get_by_text("No stored media.").wait_for()
            page.locator("#intakeToggle").click()
            assert page.locator("#addOnly").bounding_box()["height"] >= 44
            assert_no_overflow(page)
            assert not errors, errors
            page.close()
            # Intake and reconnect exercise production controls and request wiring.
            for scenario in ["normal", "response-loss"]:
                page = browser.new_page(viewport={"width": 1024, "height": 768})
                errors, mutations = attach(page, scenario)
                page.goto("http://127.0.0.1:8966/sources")
                page.locator("#workspaceProfile option").first.wait_for(
                    state="attached"
                )
                page.locator("#intakeToggle").click()
                page.locator("#sourceRequests").fill("/fixture/source.mp4")
                page.locator("#addOnly").click()
                page.locator("#batchStrip strong").wait_for()
                assert "fixture" in page.locator("#batchStrip").inner_text()
                page.locator("#workspaceProfile").select_option("other")
                assert "fixture" in page.locator("#batchStrip").inner_text()
                page.reload()
                page.locator("#batchStrip strong").wait_for()
                assert len([m for m in mutations if m[0] == "/api/runs"]) == 1
                page.locator("#batchStrip summary").click()
                page.get_by_role("button", name="Stop after current source").press(
                    "Enter"
                )
                page.get_by_role(
                    "button", name="Stopping after current source"
                ).wait_for()
                assert len([m for m in mutations if m[0].endswith("/stop")]) == 1
                assert page.locator("#batchStrip summary").evaluate(
                    "e => document.activeElement === e"
                )
                # Render a source-specific failure snapshot through the same production renderer.
                page.evaluate(
                    "workspaceRun = {...workspaceRun, status:'complete', stage:'complete', duplicate_error:'Synthetic duplicate failure', items:[{request:'Long source '.repeat(80),state:'failed',stage:'scoring',error:'Synthetic score failure'}]}; wsRenderRun()"
                )
                assert page.locator("#batchStrip details").evaluate("e => e.open")
                assert (
                    "Synthetic score failure"
                    in page.locator("#batchStrip").inner_text()
                )
                assert page.get_by_role("button", name="Retry failed work").is_visible()
                assert page.get_by_text("Finished with errors", exact=True).is_visible()
                assert_no_overflow(page)
                if scenario == "normal":
                    assert not errors, errors
                else:
                    assert all("ERR_FAILED" in e for e in errors), errors
                page.close()
            page = browser.new_page(viewport={"width": 390, "height": 844})
            errors, _ = attach(page)
            page.goto("http://127.0.0.1:8966/sources")
            page.get_by_role("button", name="Open source").nth(1).click()
            page.get_by_text("Cached media is missing.", exact=False).wait_for()
            page.get_by_role("button", name="Back to sources").click()
            page.get_by_role("button", name="Open source").first.click()
            page.locator("#manualStart").fill("5")
            page.locator("#manualEnd").fill("2")
            page.get_by_role("button", name="Save manual segment").click()
            page.get_by_text("Choose 0 ≤ start < end within the source.").wait_for()
            page.locator("video").dispatch_event("error")
            page.get_by_text("This source cannot play", exact=False).wait_for()
            assert not errors, errors
            page.close()
            page = browser.new_page(viewport={"width": 390, "height": 844})
            _, _ = attach(page, "source-error")
            page.goto("http://127.0.0.1:8966/sources")
            page.get_by_role("button", name="Open source").first.click()
            page.get_by_text("Synthetic source read failure").wait_for()
            page.get_by_role("button", name="Back to sources").click()
            assert page.locator("#sourceLibrary").is_visible()
            page.close()
            result["scenarios"].append("source-read-error-back")
            result["scenarios"].extend(
                [
                    "intake-add-only",
                    "active-run",
                    "frozen-run-profile",
                    "reload-observe-only",
                    "response-loss-observe-only",
                    "stop-wiring",
                    "failed-scoring",
                    "duplicate-error",
                    "missing-media",
                    "unsupported-media",
                    "invalid-manual-interval",
                ]
            )
            check_review_repairs(browser, result)
            check_review_boundary_controls(browser, result)
            check_primary_actions(browser, result)
            check_sources_layout_refresh(browser, result, output)
            check_source_cleanup_and_scroll(browser, result, output)
            page = browser.new_page(
                viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True
            )
            errors, _ = attach(page)
            page.goto("http://127.0.0.1:8966/sources")
            page.get_by_role("button", name="Open source").first.click()
            page.locator("#manualStart").wait_for()
            result.setdefault("styles", []).append(
                assert_intake_and_detail_styles(page)
            )
            assert_no_overflow(page)
            assert not errors, errors
            page.close()
            result["scenarios"].append("computed-slate-roles-and-all-source-targets")
            check_audit_repairs(browser, result)
            result["scenarios"].extend(
                [
                    "review-landing-defaults",
                    "all-kind-order",
                    "combined-filters",
                    "hidden-selected",
                    "narrow-back",
                    "spacing-injection",
                    "keyboard-focus",
                    "coarse-targets",
                    "empty-library",
                ]
            )
        finally:
            browser.close()
    assert set(result["scenarios"]) == REQUIRED_SCENARIOS, result["scenarios"]
    assert len(result["scenarios"]) == len(REQUIRED_SCENARIOS)
    (output / "results.json").write_text(json.dumps(result, indent=2))
    print(
        json.dumps(
            {
                "viewports": len(result["viewports"]),
                "scenarios": result["scenarios"],
                "output": str(output),
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(tempfile.gettempdir()) / "ricesuite-searcher-workspace-browser",
    )
    parser.add_argument("--browser-channel", default=None)
    args = parser.parse_args()
    check(args.output, args.browser_channel)
