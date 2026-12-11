# RiceSearcher — v1 Specification

> **Status: RATIFIED 2026-09-02; Q4 handoff contract amended 2026-09-20.**
> The expanded web-workspace behavior in §13 was ratified 2026-10-22;
> its Split workspace reference and implementation plan were settled through
> the final Q10–Q12 answers on 2026-10-22.
> The automatic-boundary and Review-control amendment in §14 was ratified
> 2026-11-15 for RiceSuite #23. The implementation was independently reviewed
> and the maintainer accepted the new clips and Review controls on 2026-11-15.
> Delivery and merge status are tracked in
> [RiceSuite PR #100](https://github.com/gidde032/RiceSuite/pull/100).
> Boundary
> contract is `ADR-001.md` (ratified and reconciled against live sibling code).
> This document is the
> implementation contract for the downstream decisions (D1–D9) the ADRs routed
> forward. Implementation is authorized and proceeds by the phase ladder in §9,
> one owning GitHub Issue per phase.
>
> Project: **RiceSearcher** — the content-sourcing pillar of the Rice harness.
> Siblings: **RiceClipper** (render) and **RicePoster** (posting).

---

## 1. Vision

RiceSearcher kills the daily "where do I even look / which part do I cut"
bottleneck for a two-celebrity beat. On demand, it pulls source material,
transcribes it, scores which moments are clippable for the beat, and files them
as **scored candidate slices** in a local, moment-deduplicated **library**. A
human reviews and selects from that library (the ratified select-and-approve
gate), and selected slices are handed to RiceClipper as exact, time-bounded
reviewed clips. Success = a daily on-demand pull reliably surfaces a
reviewable queue of good moments, and selected moments flow to RiceClipper with
their transcript and provenance intact. Target supply: **3 unique pieces/day
(~90/month)**. Road goal: **L4** — automate up to the select gate; **never
auto-post**.

## 2. Boundary (from ADR-001)

RiceSearcher owns **what/when** to clip (discovery + *time*/trim), producing
scored candidate slices. RiceClipper owns **how it looks** (blur-pad-to-9:16 +
render). RicePoster posts. "Crop lives in Clipper" is satisfied for v1 by
RiceClipper's **blur-pad** normalization (ratified 2026-09-02); true
active-speaker reframe is a later reinvestigation. RiceSearcher **never posts,
publishes, or uploads** content anywhere — it reads sources and writes local
files only.

## 3. Ratified decisions (D1–D9)

| # | Decision | Settled as |
|---|----------|-----------|
| D1 | Discovery source & acquisition | **yt-dlp pull (URL/channel) + local watch-folder**, one thin acquisition layer → shared pipeline; search-query acquisition deferred to [#15](https://github.com/gidde032/RiceSearcher/issues/15) |
| D2 | Niche definition | Versioned **beat-profile**: NL brief + few-shot good/bad exemplars; many **saved profiles**, one JSON file each (D9) |
| D3 | Transcription ownership | **RiceSearcher owns it** via local faster-whisper; source captions optional, never depended on |
| D4 | Scoring | **Hybrid**: heuristic prefilter shortlists windows → LLM scores + explains the shortlist. An explicit `score --offline` mode ranks by the heuristic score alone, with no network call, and records `scorer_model = "heuristic-offline"` ([#2](https://github.com/gidde032/RiceSearcher/issues/2)). **Amended 2026-11-15 (§14):** online scoring finds intervals with full-transcript model discovery and bounded boundary refinement, then the LLM scores each exact interval separately; offline scoring keeps the heuristic prefilter |
| D5 | Library store | **SQLite** slice index + **content-addressed disk cache** for source/clips |
| D6 | Moment dedup | Hybrid (intra-source time-overlap + cross-source transcript embedding), **advisory-only — never filters, discards, or blocks** |
| D7 | Interface | **CLI + Slate web workspace** for intake, scoring, source inspection, manual segments, review, and handoff; expanded behavior ratified 2026-10-22 in §13 |
| D8 | Handoff | RiceSearcher **writes** the reviewed interval (clamped to the source extent) through a mirrored filesystem handoff (manifest-last) with a **schema-1 superset manifest** |
| D9 | Saved profiles | Profiles are JSON files in `<data_dir>/profiles/`; id = file stem; library, dedup, review, and handoff **partition by `profile_id`**; sources shared; every scoring run names its profile; legacy rows adopt `example-beat` (ratified 2026-09-14, [ADR-002](ADR-002.md), [design spec](docs/design/profiles-spec.md)) |

## 4. Functional requirements

- **FR-1 — Acquire (D1).** `pull` accepts a YouTube URL/channel (via yt-dlp)
  **or** ingests a file dropped in the local watch-folder. Both
  produce a normalized source record + cached media in the content-addressed
  store. Acquisition never posts or authenticates to any posting surface.
- **FR-2 — Transcribe (D3).** Each acquired source is transcribed locally with
  faster-whisper to word-level timestamps pinned to the source timeline in
  seconds. Source captions may seed a fast pass but are never required.
- **FR-3 — Shortlist (D4).** The explicit offline path and the identified fallback
  for a failed online discovery section use a heuristic prefilter that scans the
  transcript and emits candidate windows (entity mentions,
  turn/laughter/sentiment/quotable signals) with cheap feature scores. Online
  scoring instead sends the whole transcript to model discovery when it fits the
  request budget, and overlapping sections otherwise (**amended 2026-11-15,
  §14**).
- **FR-4 — Score (D4, D2).** An LLM scores + explains each shortlisted window
  against the versioned beat-profile, producing a clippability score (0–1) and a
  short rationale. The `profile_id`, beat-profile version, and model id are
  recorded on the slice. A scoring run names one profile (D9); a re-score
  replaces candidate rows of that profile only. **Offline mode (#2):**
  `score --offline` skips the LLM. Each window's heuristic score becomes its
  slice score, the rationale states it was not LLM-scored, no credential is
  required or used, and scoring makes no network call. The model id recorded is
  `heuristic-offline`, which `slices`, the review UI, and the handoff manifest
  surface. Offline slices pass
  through the same dedup, select gate, and handoff unchanged. Heuristic and LLM
  scores share one `score` sort order within a profile; the ordering policy for
  mixed profiles is open in [#5](https://github.com/gidde032/RiceSearcher/issues/5).
- **FR-5 — Store scored slices (D5, ADR Q3/Q4).** Each scored candidate slice is
  written to the SQLite library with the schema in §6, including **review
  padding** metadata and editable **target in/out**. Target in/out are the
  authoritative export bounds; the padding is a fixed margin for review context,
  is never scorer context, and is never exported. Rows are
  partitioned by `profile_id`; one source may hold slices under several profiles.
- **FR-6 — Dedup signal (D6).** For each new slice, compute an intra-source
  overlap check and a cross-source transcript-embedding similarity; attach a
  **"possible duplicate" annotation** (with the matched slice id + score) when
  above threshold. This annotation **never** removes, hides, blocks, or
  deprioritizes the slice; it is display metadata only. Dedup compares slices
  inside one profile only (D9).
- **FR-7 — Inspect via CLI (D7).** CLI commands list/show library sources and
  transcripts, and list scored slices with an optional source filter. `score`,
  `slices`, `dedup`, and `handoff` require `--profile`; `profiles` lists every
  profile with its counts (D9). Detailed
  slice review, status filtering, rationale, and duplicate context belong to the
  review UI (FR-8), not a parallel CLI surface.
- **FR-8 — Review & select (D7, ADR Q5).** A local web review UI (Slate design
  system) shows candidate moments (thumbnail + transcript span + score +
  rationale + duplicate annotation), lets the human edit in/out anywhere within
  the source, and **select** slices for handoff. There is no artificial maximum
  duration. A non-finite, negative, out-of-source, empty, or inverted interval is
  rejected with a precise error and is never silently clamped. **Amended
  2026-11-15 (§14.3):** a successful save keeps the player, its playhead, and its
  play/pause state; playback from inside the saved interval stops at the saved
  end, so preview and export still agree. Cards add **Preview ±10s** and
  **Mark start / Mark end**. This is the human gate. The UI
  shows one profile at a time: a profile select in the topbar and a Profiles
  page listing name, version, sources, candidates, and selected per profile
  (D9). A slice whose version differs from its profile file is marked stale.
  The review workspace uses the full document width, with two equal cards per row
  at 900 px and above and one column below that width. Score order remains
  row-major. A card content width of 500 px uses a 34/66 preview/metadata split;
  narrower cards stack those sections. All controls and source framing remain
  available (RiceSuite #21, [feature reference](../docs/design/issue-21/progress-reference.html)).
  - **FR-8a — Media management.** The UI includes a media-management page listing
    every stored source (url, cached media, size, slice count) with a per-source
    **delete** and a whole-cache **clear**. These are **full-purge** (maintainer-
    ratified 2026-09-10): deleting a source cascades to its transcript and *all*
    its candidate slices — including `selected` and `handed_off` rows — and
    unlinks the on-disk media once no other source references it. The
    reference check and the unlink run under the cache's custody lock, which a
    pull also holds when it commits its row (and a failed pull holds for its
    cleanup), so a concurrent same-content pull never leaves a row whose media
    is gone; a pull whose cached copy was removed during transcription puts it
    back before it commits (RiceSuite #17, RiceSearcher #6). This is
    **local-only** (SQLite rows + local files; no external surface) and is the
    one deliberate exception to §7's "durable custody before any purge" lesson:
    it destroys *library* state, never a written handoff batch (those stay
    producer-write-only, and a re-pull re-delivers under a new `batch_id`). The
    destructive controls are gated by a two-step confirm in the UI; because the
    API endpoints themselves are unguarded, the review server must stay bound to
    `127.0.0.1` (its default) — do not expose it on a shared interface.
- **FR-9 — Write handoff (D8, ADR Q4 amended).** On select, extract exactly the
  saved target interval and write a filesystem handoff batch to the shared root:
  clip media + `manifest.json` written **last** as the atomicity signal, with the
  schema-1 superset contract in §7. The handoff transcript is rebuilt from source
  words intersecting the measured exported interval; RiceClipper independently
  transcribes the exported bytes and remains authoritative for caption and lyric
  timing. A batch holds the selected slices of one profile and carries `profile_id`
  per clip. Producer only ever writes; it never deletes or ingests. Batch identity
  is stable and idempotent.
  The compact handoff tracker observes the current attempt's actual checking,
  preparation, and whole-batch commit boundaries. Prepared clips are not reported
  handed off until publication and library marking succeed. A failure after
  filesystem publication is unconfirmed, even when cleanup removes the batch,
  because a consumer may already have observed it. Per-card progress stays
  separate from saved-window validation and identifies only the attempt's profile
  and participating slices.
  `POST /api/handoff` accepts an optional single-use `observation_id` (1–64
  ASCII letters, digits, underscores or hyphens). The browser creates a fresh ID
  for every mutation attempt. `GET /api/handoff/progress/{observation_id}?profile=…`
  observes that exact attempt without taking the handoff/library lock. Up to
  64 process-local records are retained; no worker or durable history is added.
  Tab-local session storage reconnects on reload while the record remains
  available. Read/response loss freezes the last-known progress as unknown and
  makes read-only queries; it never retries the mutation. Polling runs every
  700 ms while active and stops at a terminal result or explicit abandonment.
  An unavailable record after expiry/restart remains unknown and releases the
  browser's busy controls without retrying work. The latest result
  persists across list/filter refreshes and names its original profile.
- **FR-10 — Safety.** No network call posts, publishes, or uploads content. The
  only outbound calls are source acquisition (yt-dlp fetch) and the scoring LLM
  API; neither touches any account, platform, or posting surface.

## 5. Non-functional budgets

- **Coverage floor:** 90% is enforced locally and in RiceSuite CI through pytest.
  The Phase-1 walking skeleton measured 98.2%, and the floor was calibrated below
  that result to leave headroom for later phases. (Siblings: RicePoster 43%,
  RiceClipper 85%.)
- **Scoring cost:** The offline heuristic path and its fallback send only
  shortlisted windows to the scorer. Online discovery may see the whole
  transcript (**amended 2026-11-15, §14**). One discovery prompt is at most
  60,000 UTF-8 bytes, a practical request budget rather than a token estimate or
  provider limit; no N is fixed yet.
- **Pull latency:** on-demand pull of one ~30-min source completes transcription +
  scoring within a target measured at Phase 2 (dominated by faster-whisper on CPU).
- **Local-first:** no cloud storage; SQLite + local disk only. Media cache is
  content-addressed and de-duplicated on disk.
- **Handoff atomicity:** clips and a temporary manifest are prepared without a
  database write lock; the final manifest becomes visible only after the selected
  snapshot is revalidated under a short transaction. A reader never sees a partial
  or losing concurrent batch, and a failed write leaves no pickup-visible artifact.

## 6. Library — candidate-slice schema (D5, SQLite)

Schema v4 adds durable `origin` (`scored`/`manual`), nullable `score` and
`heuristic_score`, and `window_edited` independent of lifecycle status. Existing
rows backfill as scored; identifiable legacy edited windows retain protection.
Sources add `transcription_state`: legacy and successful-empty transcripts are
`complete`, newly retained acquisition is `pending` until ASR commits successfully.
The web worker retains that checkpoint on failure; legacy CLI pull keeps its
original cleanup and error contract. No run is persisted or automatically resumed. App-owned browser intake lives
inside the media cache, with reference-aware cleanup across retained retries.
Stop discards unstarted upload staging, startup removes orphaned staging, and
whole-cache cleanup includes those files; completed source checkpoints remain
until the user deliberately purges them.

The v4 rebuild is transactional and preserves existing IDs, profile/status/window
values, duplicate links, and indexes. Manual IDs use a separate `manual:<uuid>`
namespace. Review and handoff order manual creation time/id first, then scored
score descending/creation time/id; duplicate annotations never influence order.


One row per candidate slice (finalized at Phase 2). **Provenance is normalized:**
the slice row stores only `source_id` (a foreign key into `sources`); the full
provenance (`kind`, `ref`, `title`, `channel`, `published_at`, `acquired_at`,
word-level transcript) is recovered by joining `sources` / `transcript_words`
rather than copied onto every slice. The handoff writer (Phase 5) resolves these
at write time.

- `id` — stable slice id (deterministic from `source_id` + `profile_id` + the
  intended window: `{source_id}:{profile_id}:{in_ms}-{out_ms}`).
- **Provenance:** `source_id` (FK → `sources`).
- **Profile (D9):** `profile_id` (file stem of the profile; legacy rows carry
  `example-beat` after the schema v3 migration).
- **Window (ADR Q4 amended):** `pad_in`, `pad_out` are review metadata: a fixed
  margin around the initial interval on the source timeline. The scorer never
  sees them and handoff never exports them. `target_in`, `target_out` are editable
  at review and become the authoritative final export interval. They may span any
  non-empty interval within the source.
- **Boundary provenance (schema v5, §14):** `extraction` is a JSON object with
  the discovery `methods` (`model-full`, `model-chunk`, `heuristic-fallback`, or
  `heuristic-prefilter`), the refinement outcomes (`refined`,
  `needs_more_context`, `refinement_failed`), `needs_review`, the discovery and
  refinement `model`, and one record per coalesced proposal with its model
  claims. Human window edits also snapshot the initial bounds as
  `original_window`, without changing discovery provenance. Rows scored before
  v5 have no recorded discovery method; they start with `{}` and may later hold
  only this original-window snapshot after an edit.
- **Content:** `transcript_span` (text), `transcript_words` (word timings ref).
- **Score (D4):** `score` (0–1), `rationale`, `heuristic_features`,
  `beat_profile_version`, `scorer_model`.
- **Dedup (D6):** `dup_of` (matched slice id | null), `dup_score`, `dup_kind`
  (`intra`|`cross`) — advisory only.
- **Rights (ADR Q3):** `rights_risk` (low/med/high + note).
- **Lifecycle:** `status` (`candidate`|`reviewed`|`selected`|`handed_off`|
  `rejected`), timestamps.

Media bytes (source + any extracted preview/clip) live in a content-addressed
cache dir keyed by hash, referenced by the row — never inlined in SQLite.

## 7. Handoff — Searcher→Clipper contract (D8, seeds from Phase 1)

Mirrors the RiceClipper→RicePoster **mechanism** (see
`../clipper/docs/integration/riceposter-handoff.md`) — **not its directory**.
RiceSearcher writes to its **own** handoff root, `RICESEARCHER_HANDOFF_DIR`
(default: the path `rice data location` reports, `~/ricesearcher-handoff` on a
legacy install), which RiceClipper reads from; RiceClipper's
rendered output goes to the **separate** `~/riceclipper-handoff` (where RicePoster
pulls). RiceSearcher and RicePoster never share a directory — RiceClipper is the
intermediary. The mechanism: one directory per batch; media files + `manifest.json`
written **last** via atomic rename as the completeness signal; FIFO by `created_at`;
dedupe by stable `batch_id`; **producer only writes** and never manages lifecycle.

**Superset manifest schema** (adds what Clipper's already-cut-clip manifest lacks):

```json
{
  "schema_version": 1,
  "batch_id": "batch_<ts>_<rand>",
  "created_at": "<ISO8601Z>",
  "producer": "ricesearcher",
  "clips": [
    {
      "file": "clip_1.mp4",
      "position": 1,
      "source_ref": "<url|path>", "source_title": "...", "published_at": "...",
      "source_window": { "pad_in": 0.0, "pad_out": 0.0, "target_in": 0.0, "target_out": 0.0 },
      "clip":          { "duration": 0.0, "target_in": 0.0, "target_out": 0.0 },
      "transcript": "plain-text transcript span",
      "score": 0.0, "rationale": "...",
      "rights_risk": "low|med|high",
      "beat_profile_version": "...",
      "profile_id": "...",
      "scorer_model": "claude-haiku-5-5 | heuristic-offline"
    }
  ]
}
```

The clip file is the reviewed target interval — exported exactly when it lies
within the source, and **clamped to the true source extent** when the reviewed
`target_out` runs past the media's end (e.g. an ASR word end beyond the container
duration). The manifest describes the interval **actually exported**:
`source_window.pad_in == source_window.target_in == saved target_in`, and
`source_window.pad_out == source_window.target_out ==` the exported end — equal to
the saved `target_out` for an interval fully within the source, otherwise the
clamped source end. These fields therefore describe the bytes actually exported,
not the original candidate padding retained in SQLite. `clip.duration` is the
**measured** duration of the written file (equal to `target_out - target_in` for
the common in-bounds case), with clip-relative `target_in = 0` and
`target_out = duration`. `transcript` is rebuilt from source transcript words
intersecting the exported interval. RiceClipper does
not import those word timings: it transcribes the received file afresh, so captions
and lyric anchors use the exact clip borders and a clip-relative timeline.

**Consumer:** RiceClipper's "Pull from Searcher" consumer is implemented (Issue
#8). It copies each clip into durable job custody, retains the complete manifest
metadata, and runs its normal transcription/review/render flow without trimming
the imported bytes or importing Searcher's transcript timings. See
[`docs/integration/riceclipper-pickup-plan.md`](docs/integration/riceclipper-pickup-plan.md).

> **Residual two-phase gap (accepted).** The handoff writes the batch to disk,
> then marks the slices `handed_off` in one DB transaction — but there is no
> transaction spanning the filesystem write and the DB mark. If the process dies
> strictly between them, a complete batch exists on disk while the slices remain
> `selected`, so a retry re-delivers them as a **new** `batch_id`. The window is
> tiny (a human-driven action) and both are individually correct; the consumer
> should therefore be robust to the same source content arriving in two batches
> (content-level idempotency, not only `batch_id` dedup).

For ordinary concurrency (no process crash), each handoff prepares only a temporary
manifest. Under a short SQLite write transaction it re-reads every snapshotted row;
only an unchanged selected snapshot receives the final `manifest.json` and moves to
`handed_off`. A concurrent edit or losing handoff is discarded while still invisible
to the consumer, and filesystem cleanup happens after the transaction releases its
write lock.

**Integration-ledger lessons applied up front** (from the verified suite
contracts `../clipper/docs/integration/riceposter-handoff.md`,
`../clipper/docs/integration/searcher-pickup.md`, and this pillar's
`docs/integration/riceclipper-pickup-plan.md`): stable idempotent batch identity
(a render/selection revision creates the id once; retries reuse it); durable
custody before any purge; manifest-last atomicity; strict `batch_id` /
filename safe-format + resolved path containment (symlinks unsupported);
whole-batch default with explicit, named partial; a paired-ref compatibility
gate when the consumer is built.

## 8. Design / module boundaries

- `acquire/` — yt-dlp adapter + watch-folder ingest → normalized source record.
- `transcribe/` — Searcher's faster-whisper adapter over RiceSuite's shared
  model construction and word-level inference; Searcher retains its own output
  and error contract (ADR-001 post-burn-in amendment, RiceSuite #5).
- `extract/` — online discovery/refinement plus the offline heuristic prefilter
  → candidate windows.
- `score/` — beat-profile loader + LLM scorer.
- `library/` — SQLite store + content-addressed media cache + dedup.
- `handoff/` — batch writer (manifest-last, superset schema, containment).
- `cli/` — pull/list/inspect/select commands.
- `web/` — Slate-styled FastAPI + vanilla-JS review UI (Phase 4).
- Stack: Python + FastAPI, faster-whisper, yt-dlp, a local embedding model for
  dedup, Anthropic API for scoring. Local-first throughout.

## 9. Phase outline (each ends in a usable increment)

- **Phase 1 — Acquire + transcribe skeleton.** `pull <url|file>` → cached source +
  word-level transcript in the SQLite library. *Usable:* pull a source and read
  its transcript. (Walking skeleton — measure budgets here.)
- **Phase 2 — Extract + score.** Original delivery: heuristic prefilter → LLM
  scoring against the beat-profile → scored candidate slices with padded +
  intended in/out. *Usable:* a pull yields scored, inspectable moments via CLI.
  **Amended 2026-11-15 (§14):** online scoring now uses model discovery and
  refinement; explicit offline scoring retains the heuristic prefilter.
- **Phase 3 — Dedup signal.** Advisory possible-duplicate annotation (intra-source
  + cross-source embedding). *Usable:* the library flags near-dupes without ever
  filtering them.
- **Phase 4 — Slate review UI + select gate.** Local web UI to browse, edit
  in/out, and select. *Usable:* visually review and select moments.
- **Phase 5 — Handoff writer.** On select, write the mirrored superset handoff
  batch to the shared root. *Usable:* selected slices land as a handoff batch.

## 10. Risks

- **Taste (routed-forward spike).** Whether LLM segment-scoring picks
  niche-clippable moments well enough to trust. A prototype on real episodes gates
  any move toward auto-select; v1 keeps the human select gate regardless.
- **Rights.** Source material is copyrighted; `rights_risk` is tracked per slice,
  content stays off any public surface, repo is private.
- **Transcription cost/latency.** faster-whisper on CPU for long podcasts;
  measured and budgeted at Phase 1–2.
- **yt-dlp fragility.** Source-site changes can break acquisition; the local
  watch-folder is the always-available fallback door.

## 11. Open questions (deferred, labeled)

- **Taste spike** (routed forward) — design it as a prototype; gates auto-select.
- **Scheduled-monitor watcher** (ADR Q2) — future-enhancement Issue; on-demand
  pull is the v1 foundation.
- **Search-query acquisition** — deferred to
  [Issue #15](https://github.com/gidde032/RiceSearcher/issues/15) as the first
  post-v1 feature; v1 accepts YouTube URLs/channels and local files.
- **RiceClipper roadmap edit** — retire Path 1/Path 2 extraction into RiceSearcher
  (ADR Action Item #4), against the real Clipper repo with approval.
- Final numeric budgets (coverage floor, scoring token cap, pull latency) —
  calibrated at Phase 1–2 against the skeleton.

## 12. Definition of done (v1)

A working prototype for the maintainer's own daily use: `pull` (URL or local
file) reliably produces scored, moment-annotated candidate slices in the library;
the Slate review UI surfaces them for select-and-approve with source-bounded in/out;
selected slices are written as a valid, atomic handoff batch with transcript +
provenance; format/lint/type/tests-with-coverage-floor gates are green; and no
code path can post, publish, or upload content. Not hardened for external users.

## 13. Expanded web workspace (ratified 2026-10-22)

**Behavior, Split workspace reference, and implementation plan: RATIFIED by Finn,
including final Q10–Q12 answers. Existing-style reuse and automated style/layout
regression coverage are REQUIRED.** Delivery is owned by RiceSuite
[#96](https://github.com/gidde032/RiceSuite/issues/96). This section expands D7
and the minimal review-only interface in FR-7/FR-8; earlier behavior remains in
force except where explicitly extended below. Ratification records the product
contract, not a claim that these capabilities are implemented.

### 13.1 Navigation and source intake

- Searcher's navigation is **Sources / Review / Profiles**, inside the existing
  suite Search tab. Sources replaces Media and retains its source-deletion and
  whole-cache controls with their existing confirmations and custody guarantees.
  The library selection also supports batch deletion after confirmation.
  The confirmed set includes any selected sources hidden by the library filter.
- **Review remains the landing page** (Q10B). Preserve its existing default
  candidate-status filter; the new segment-kind filter defaults to All.
- Sources supports batches of supported source URLs, browser file-picker/drop
  imports, and local file paths. File-picker/drop transfers are confined to the
  local application; no external content-upload surface is introduced.
- Intake offers explicit **Add only** (acquire and transcribe) and **Add & score**
  under one chosen profile. Adding a source never selects or hands off a segment.
  Transcription remains part of import, including for manual-segment workflows.
- Stored sources may be selected for a separate scoring/re-scoring batch.
  Current CLI defaults and options remain available: transcription model,
  scoring-model override or offline scoring, explicit scoring profile, and
  duplicate-similarity threshold. Offline scoring remains visibly identified.
- Sources and transcripts remain shared; slices, manual segments, scoring,
  duplicate annotations, review, and handoff remain profile-scoped (D9).

### 13.2 Source inspection and manual segments

- A source can be opened for full-source native video playback, full-transcript
  inspection, and browsing its candidate segments within the chosen profile.
- Playback uses cached source media. No artificial source-duration cap is
  introduced. Browser-compatible source encodings are supported; unsupported or
  missing media receives an actionable playback error. Automatic preview-format
  conversion is excluded from this release.
- The user can mark start/end from the playhead, edit start/end timestamps,
  preview that interval, and **Save manual segment** into the chosen profile.
  Timestamp controls are sufficient; a graphical trim timeline is not required.
- A manual segment can be created without running a scorer and without useful
  transcript text. Its human origin is retained, it is clearly shown as
  **manual/unscored**, and no numeric model score is fabricated for it.
- Re-scoring preserves manual segments as well as existing human-reviewed
  segments. Manual identity/protection must not depend on pretending that a model
  scored it or on a numeric score used for ordering.
- Manual segments use the existing source-bounded validation and human
  review/select/handoff workflow. Saving an interval does not auto-select it;
  Searcher's Select and Send selected gates remain explicit. Handed-off segments
  remain terminal. Rights, source provenance, and profile identity are retained.
- The Review page retains current review controls and gains source-specific
  browsing and a segment-kind filter **All / Manual / Scored**, combined with
  source and status filters (Q12). All shows manual segments first in creation
  order, then scored segments in descending score order with stable tie-breaks.
  Filtering by kind shows that kind using its same within-group order.
- Saving a manual segment records human review without selecting it. Its
  View in Review action reveals that saved item with appropriate kind/source/status
  filters. It does not silently change the default landing-page status filter.
- Handoff follows the same manual-first / scored order for all selected segments
  of the profile. Browsing filters do not narrow the selected handoff batch;
  report selected counts and any selected items hidden by current filters.

### 13.3 Duplicate checks

- Run one profile-scoped advisory duplicate check after a scoring batch, and
  expose an on-demand **Check duplicates** action with the existing threshold
  option. Duplicate-check failure does not discard successful scoring results.
- Duplicate flags never hide, remove, block, or lower the ranking of a segment.
  This expansion does not introduce a score cutoff or automatic selection.

### 13.4 Processing batches and recovery

- One processing batch runs at a time, processing its sources sequentially.
  Browsing, playback, and review remain usable while processing continues.
- Work continues across page navigation, browser refresh, and browser closure
  while RiceSuite is running. The UI reconnects to the current run and reports
  actual source/stage progress and individual results; observing a run does not
  repeat the operation that started it.
- One failed source does not stop the remaining batch. Keep successful work and
  identify each failed item and stage. Retrying failed work is an explicit user
  action and reuses completed acquisition/transcription rather than repeating
  successful stages. In particular, a failed score leaves its imported source
  available for a scoring-only retry.
- **Stop after current source** finishes the source in progress and starts no
  further source. Completed work remains; unstarted items are identified.
  Interrupting an active download/transcription/score is excluded.
- A RiceSuite or Searcher-process restart interrupts unfinished work. Completed
  sources and saved results remain. Nothing silently resumes or automatically
  retries; the user explicitly starts unfinished work again. No restart-resumable
  queue or durable batch-history feature is promised.

### 13.5 Preserved boundaries, exclusions, and design gate

- Preserve Slate, the suite shell, profile listing/switching (read-only), existing
  review/media/handoff behavior, the three human judgement gates, and every
  existing quality gate and coverage floor.
- Excluded: keyword discovery, scheduled sourcing, profile editing, waveforms or
  graphical timelines, automatic playback-format conversion, restart-resumable
  queues, interruption of an active source, and transcription-skipping imports.
  These exclusions are not commitments to future delivery.
- Finn selected **Split workspace**: a persistent source library beside the
  source inspector on wide screens, with intake expanding inline. The comparison
  is `docs/design/workspace/mockups/searcher-layouts.html`; only its Split
  workspace layout is selected. Existing production styles own appearance;
  the mockup's standalone CSS and preview width cap are not production authority.
  `docs/design/workspace/reference-contract.md` records the exact selected
  artifact, authoritative amendments, style/geometry contract, and required
  intake/playback/manual/review/progress/error/narrow states.
- For the Sources layout refresh ([RiceSuite #101](https://github.com/gidde032/RiceSuite/issues/101)),
  Finn selected an independently scrolling desktop library beside a larger
  full-frame inspector. Filtering by title or path preserves batch selections.
  The intake and scoring toolbar shares its row with batch progress on wide
  screens. At widths below 900 px, the library remains the initial view and
  **Back to sources** restores list position and focus from player detail (Q11A).
  The reference contract sets the responsive geometry and control placement.
- Production implementation follows the ratified reference contract and
  `docs/design/workspace/implementation-plan.md`, using a gpt-6.1-sol xhigh
  implementation agent, three cold reviewers (correctness, contracts, skeptic),
  repair with regressions, and parent validation before a checked-out green-CI
  draft PR is presented for maintainer review. Ready/merge/release remain
  maintainer-only.

Decision evidence: twelve numbered questions over five rounds, one bounded
manual-segment expansion discussion, and a final consolidated ratification.
The material assumptions resolved were UI parity versus new CLI capabilities,
batch scope, human-created segments without model scores, source playback
versus format conversion, and process-lifetime versus restart-resumable work.
No unresolved research prerequisite blocks visual discovery.

### 13.6 Existing UI conventions and enforceable visual contracts

Required by Finn when selecting Split workspace:

- Implementation follows the existing shared stylesheet, spacing constants,
  component patterns, and UI quality of the other RiceSuite interfaces. Load the
  canonical `ricesuite/shell/slate.css` before Searcher's page stylesheet and
  reuse its tokens; retain current Searcher controls, focus/error treatments,
  typography conventions, native video controls, and reviewed-card behavior.
- Derive page spacing and new layout gaps from named constants, following the
  existing spacing-unit pattern. Do not copy the prototype's independent palette,
  spacing literals, control dimensions, or preview-only maximum width.
- Automated tests must pin stylesheet loading/reuse, spacing derivation, computed
  styles, and layout across the supported viewports and breakpoint boundaries.
  Tests must exercise rendered production HTML/CSS/JS with disposable fixtures;
  a mockup screenshot or a class-name substring assertion alone is insufficient.
- Verify overflow, responsive placement, full-frame media, reachable controls,
  keyboard focus, and established interaction target sizes in normal, empty,
  busy, error, and long-content states. Screenshots supplement computed geometry
  and style assertions. The implementation plan must wire these checks into CI
  without weakening existing gates or any pillar's coverage floor.

## 14. Automatic boundaries and Review controls (ratified 2026-11-15)

**Ratified contract; implementation independently reviewed and visually accepted
by the maintainer on 2026-11-15.** Delivery is owned by RiceSuite
[#23](https://github.com/gidde032/RiceSuite/issues/23), with merge status in
[PR #100](https://github.com/gidde032/RiceSuite/pull/100). This amendment supersedes
the heuristic-only online discovery description in D4, FR-3 and §5, and the
player-reload requirement in FR-8; those passages carry amendment notes.

Implemented settings (`ricesearcher/extract/boundaries.py`): a 60,000-byte
discovery prompt budget; four-word timestamp references; 480 s sections that
overlap by the 180 s ceiling; at most 12–30 full-request proposals (one per two
minutes) and 8 per section; refinement context of at most 45 s per side and
1,000 words. A refined interval must keep at least half of the proposal, and the
proposal must be at least a third of the refined interval; otherwise it counts as
a different moment. Intervals pad into adjacent silence by at most 0.5 s before
and 1 s after, never past half the gap to a neighbor word. A word start up to
1 s before the previous start is clamped forward; a larger regression stops the
run as a malformed transcript. Scoring requests hold
at most 12 windows each and get one application retry. A card whose interval a
person edited shows "edited by hand": its provenance describes the original
interval.

### 14.1 Discovery, refinement and exact scoring

- Online scoring uses **full-transcript discovery with fine timestamp
  references, then a separate bounded boundary-refinement call**. Refinement
  checks the opening, necessary setup, payoff and ending of the same proposed
  moment. Resolve model boundaries to real source-word timings and validate
  finite, ordered, source-bounded intervals before scoring.
- Score the exact final interval and its intersecting source-word text in a
  separate scoring stage. A discovery or refinement claim is not a score or
  human playback label. Preserve the meaning and provenance of existing scores;
  do not silently stamp old candidates as having used the new method.
- Use the full transcript when it fits a documented practical request budget.
  An oversized transcript or failed full request uses bounded overlapping
  chunks, with enough overlap to contain a moment up to the automatic ceiling.
  Record actual discovery method, retries, fallback and refinement outcome.
- Model requests have bounded retries: one application retry after an invalid
  or failed attempt. Retain successful proposals across retries and fallback;
  do not silently lose an entire source section. A chunk that still fails uses
  an explicitly identified deterministic fallback for that chunk. Missing
  credentials surface as an error, never a successful model/fallback run.
- The monotonic word-start clamp is a planning-only normalization for model
  references and word-index lookup. It never retimes `Source.words`; scoring
  text, persisted `transcript_span`, and handoff transcript text use the
  original source words whose raw timings strictly intersect the final interval
  (a word ending at the start or starting at the end is excluded).
- If refinement fails after its retry, or reports necessary setup/payoff beyond
  its bounded context, keep the **original discovered interval**, score that
  interval, and show a visible unrefined/needs-review flag. Preserve other
  successful results. Do not present an unresolved refinement as complete.
- Explicit offline scoring retains its heuristic behavior and visible
  `heuristic-offline` identity, with no model request or credential required.

### 14.2 Length, variety, identity and data protection

- A worthwhile, self-contained moment contains its necessary setup and payoff.
  Primary success needs no adjustment or only a few seconds trimmed; roughly
  10–15 seconds of trimming is moderate success. Scores alone cannot prove this.
- Meaningful clips **under 12 seconds are allowed**; there is no inherited
  12-second minimum. About 90 seconds is a soft target and 180 seconds is the
  automatic safety ceiling. Human-edited and manual intervals retain the
  existing source-bounded contract without an artificial duration maximum.
- There is no minimum score or requirement to fill candidate capacity. Keep
  low-rated candidates available. Meaningful shorter/nested/overlapping moments
  may coexist; avoid flooding a story with near-identical proposals.
- Coalesce identical final source/profile intervals before scoring while
  retaining their proposal provenance. This is candidate identity, not a change
  to advisory duplicate annotations: near-overlap annotations do not hide,
  remove, block or lower a stored segment's ranking.
- Preserve source/profile partitioning, old scores, and every manual, edited,
  reviewed, selected and handed-off protection on re-score and migration.
  Ordinary scoring never edits existing profiles. Packaged examples and the
  generic prompt use length-neutral language consistent with this section.
  Any separately authorized profile maintenance remains narrowly scoped;
  changing its version marks old scores stale without automatically rescoring.

### 14.3 Review-card context and playhead controls

- **Preview window** sits between **Reset bounds** and **Preview ±10s**. It seeks
  the existing player to the visible selected start, plays to the visible end
  (clamped to the media extent), then stops. It saves nothing and remains
  available for terminal cards with playable media, just like context preview.
- Add **Preview ±10s** to each Review card. It temporarily plays from
  ten seconds before the chosen start through ten seconds after the chosen end,
  clamped to the media extent, and stops at the contextual end. This does not
  change saved boundaries, scores or selection. It is not a pair of seek buttons.
  The chosen interval is the current visible in/out pair, including valid edits
  after a failed save; invalid visible bounds show an error without playing.
- Add **Mark start** and **Mark end** using the current source-video playhead,
  like the Sources inspector. Each valid mark saves immediately, as typed time
  changes do. Do not introduce a staged Save/Cancel workflow.
- Reuse source-bounded validation. Failed edits retain typed values and show a
  precise error; persisted boundaries change only on success. A successful mark
  must preserve the playhead and playback state rather than reload/jump the
  source. Normal interval preview must continue to reflect saved boundaries.
- **Reset bounds** restores the original suggested/created interval through the
  same validated save, preserving review status and playback. The original pair
  is snapshotted in extraction metadata before the first edit, so later edits
  and reloads cannot replace it. Previously edited scored rows can recover their
  millisecond original from canonical IDs; unknown older manual/noncanonical
  originals disable this action rather than inventing bounds. Restoring bounds
  retains human-edit protection from automatic re-scoring. **Reset status** is
  the separate existing return-to-candidate action and preserves current bounds.
- Preserve native video controls, the existing Slate styles and responsive card
  geometry, keyboard accessibility, visible method/review-status labels and
  pending-mutation/terminal-item protections. Use actual method names rather
  than anonymous X/Y/Z labels in review material. Do not auto-select or hand off.

### 14.4 Verification and delivery boundary

- Verify full/chunk budget dispatch, retry bounds, cross-chunk moments, section
  failures, missing credentials, invalid timestamps, short moments, duplicate
  coalescence, original-interval retention and exact scoring text. Prove
  successful-result and human-edit preservation with disposable fixtures.
- Test the new Review controls against real rendered production UI and synthetic
  media, including source-edge clamping, automatic stop, native seeking,
  immediate saves, invalid edits, playback continuity, keyboard use, responsive
  placement and selection/handoff races. Keep all existing gates and floors.
- Reconcile the affected spec/ADR, scorer-context/padding and handoff docs in
  the same delivery. Review padding is not a substitute for correcting the
  saved interval; handoff still exports the exact reviewed bytes.
- Implement on a focused isolated branch; open a draft PR after the first
  coherent green commit; run three cold reviews (correctness, contracts and
  standing skeptic), repair accepted findings with fail-before-fix regressions,
  and return a green-CI draft PR. Do not claim human playback validation from
  transcript checks, model scores or CI.
- The initiating agent independently reviews the returned PR before the
  maintainer visually tests new clips. Marking ready, merging and release remain
  maintainer-only. Use a closing keyword only when the actual issue acceptance
  requirements are satisfied; never close the issue merely for starting work.
