# Changelog

All notable changes to RiceSearcher are documented here. This project adheres to
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed — RiceSuite #101 (Sources layout refresh)

- The Sources library scrolls on its own beside a larger full-frame player, with a
  title and path filter that keeps batch selections. Opening a source and selecting
  it for scoring are separate controls.
- Intake groups the URL/path field with local file selection and drop. Batch
  progress sits beside the active add or score actions.
- **Delete selected** joins **Delete all** (formerly Clear entire cache) in the
  library footer. Its confirmation covers the exact selected set, including sources
  hidden by the filter, and reports blocked or unconfirmed deletions.
- Full transcript, Segments, and Source details stay visible in one scrolling
  inspector. Source details keeps confirmed single-source deletion.
- Source durations round to whole seconds, so 119.6 s shows as 2:00, not 1:60.

### Changed — RiceSuite #23 (automatic boundaries and Review controls)

- Online scoring (CLI and workspace) now finds moments with full-transcript model
  discovery and a separate bounded boundary-refinement request per moment, then
  scores each exact final interval. Oversized or failed full requests use
  overlapping 480 s sections; a section that still fails after one retry uses an
  identified heuristic fallback. Missing credentials stop the run before any request.
- An unresolved refinement keeps the original discovered interval with a visible
  "needs review" flag. Clips under 12 s are allowed; 180 s is the automatic ceiling.
  Identical final intervals become one candidate that keeps every proposal.
- Schema v5 adds per-slice boundary provenance; existing rows keep their ids and
  scores and show no method. Offline scoring is unchanged.
- Review cards add **Preview ±10s** and **Mark start / Mark end**. Saves no
  longer reload the player, so the playhead and play state survive. A hand-edited
  interval shows "edited by hand" beside its original provenance.
- The packaged example profile and the scorer prompt no longer favor a clip length.
- Boundary-reference start clamping is planning-only: source words remain
  unchanged, and scoring, persisted transcript spans, and handoff transcripts
  use the original intersecting source words. Collected scoring usage now marks
  application retry attempts and reports them separately from SDK transport
  retries.
- Visual-review repairs: context preview follows the visible edited interval,
  including after a refused save. **Reset bounds** restores the persisted
  original without changing status/playback or removing human-edit protection;
  **Reset status** names the existing return-to-candidate action explicitly.
- **Preview window** seeks and plays the visible selected interval, then stops,
  without saving. It sits between Reset bounds and the shortened **Preview ±10s**
  label; both previews use the existing native player.

### Added — RiceSuite #96

- Sources intake, serial process-lifetime batches with explicit stage retries and
  stop after current, full-source inspection, and reviewed/unselected manual segments.
- Combined status/source/kind browsing and profile-wide handoff counts, including
  selected items hidden by filters. Manual origin and absent scores survive re-score;
  saved human window edits remain protected after a status reset.
- Transactional schema v4 preserves legacy rows, identities, annotations and indexes,
  adds source transcription checkpoints, nullable scores, origin and edit markers.
- Production browser geometry/style/playback and primary-action checks are required
  in Searcher CI, with a checked scenario inventory and computed palette/target checks.
- Background completion preserves active inspection and source filters; observation
  preserves expanded details/focus and reconnects after initial read failure.
- Upload staging cleanup respects retained retries and full-cache/startup cleanup;
  advisory duplicate changes cannot cancel a selected handoff.


### Fixed

- The standalone CLI (`ricesearcher score`, `profiles`, `handoff`, ...) now
  uses the paths `rice data location` reports when `RICESEARCHER_DATA_DIR` or
  `RICESEARCHER_HANDOFF_DIR` is unset. After `rice data cutover` it had kept
  reading the stale `~/.ricesearcher` copy (RiceSuite
  [#73](https://github.com/gidde032/RiceSuite/issues/73)).
  - **Before using it on a cut-over install:** the old CLI recreated
    `~/.ricesearcher` (and may have written `~/ricesearcher-handoff`) after the
    cutover, and the fixed CLI no longer reads either. Check both by hand, move
    any profiles, sources, or unpicked batches you want into the paths
    `rice data location` reports, then delete them.
  - With both paths set, `ricesuite.env`'s `RICESEARCHER_PROFILES_DIR` now still
    applies, as it does under `rice start`.
  - `python -m ricesearcher.web` reports an invalid suite configuration as a
    one-line error (exit 2) instead of a traceback.
    
### Changed

- **The scorer defaults to Claude Haiku 5.5** (`claude-haiku-5-5`, RiceSuite
  [#75](https://github.com/gidde032/RiceSuite/issues/75)), by maintainer direction, replacing `claude-haiku-4-5`; its
  budget rises from 2048 to 8192 tokens because the model thinks before it
  answers. `RICESEARCHER_SCORER_MODEL` and `score --model` still override it.

### Documentation

- Updated the Searcher spec and roadmap to reflect the enforced 90% coverage
  floor and the delivered offline scoring and mypy gate (RiceSuite
  [#68](https://github.com/gidde032/RiceSuite/issues/68)).

### Added

- Searcher review now fills the available width with two score-ordered cards per
  row at 900 px and above, and adaptive preview/metadata layout (RiceSuite #21).
- Compact handoff status shows actual clip preparation and batch commitment,
  with separate participating-card progress. A process-local, profile-scoped
  observation endpoint supports read-only reconnection after a lost response or
  reload; publication without final library confirmation is shown as unconfirmed.
  No mutation is retried by polling, and no durable progress history is added.

- First-time-user README: requirements (Python versions, ffmpeg, disk and model
  downloads), venv install, configuration table, an offline-first first run, how
  each stage works, beat profiles, the RiceClipper handoff layout, and
  troubleshooting.
- `score --offline` (#2): ranks candidates by the heuristic prefilter score with
  no API key and no network call. Offline slices record
  `scorer_model = "heuristic-offline"` and a "not LLM-scored" rationale. `slices`
  marks them `offl`, and the review UI shows an *offline score* badge. The
  README's First run now walks the whole flow offline. `--offline` and `--model`
  are mutually exclusive.
- Handoff manifest clips carry `scorer_model`. This is an additive field; the
  schema version stays 1.
- CI job `tests (Python 3.14)` (not required): runs the test suite on 3.14 and
  checks that the runtime pins resolve there.

### Fixed

- A source deleted, a cache cleared, or a failed pull cleaned up while a pull of
  the same content ran could leave that pull's committed row pointing at a
  removed media file. Each removal now checks references and unlinks under a
  cache custody lock (an flock beside the cache directory) that a pull also
  holds when it commits, and a pull puts back a cached copy removed during its
  transcription (#6).
- `score` with no Anthropic credential now fails before any request with
  `ANTHROPIC_API_KEY is not set; …` instead of the SDK's generic
  "Could not resolve authentication method".
- The test suite ignores `RICESEARCHER_*` variables exported in the developer's
  shell. With `RICESEARCHER_PROFILES_DIR` exported, the packaging test failed and
  six test files seeded `example-beat.json` into that directory.
- `credentials.env.example` no longer lists the retired
  `RICESEARCHER_BEAT_PROFILE`, documents `RICESEARCHER_EMBED_MODEL`, and ships
  the API key commented out, so an unedited copy doesn't send the placeholder.

### Security

- **The review app refuses cross-site requests** (RiceSuite
  [#14](https://github.com/gidde032/RiceSuite/issues/14)). It now runs the
  RiceSuite gateway's Host/Origin guard itself (`ricesuite.localguard`), on
  the port it is bound to (`8791` in RiceSuite, `8765` standalone): a request
  not addressed to `127.0.0.1:<port>` or `localhost:<port>` gets 421, and a
  POST, PATCH or DELETE whose `Origin` is neither the app's own loopback
  origin nor the gateway's (`http://127.0.0.1:8790` or
  `http://localhost:8790`) gets 403, as does `Origin: null`. Requests without
  an Origin (curl, scripts) are unaffected. Tests address the app as
  `http://127.0.0.1:8765`. `ricesearcher review --host` now accepts only
  `127.0.0.1` or `localhost`, the names the guard answers.
- **Pages can't be framed by another site, and cached media runs no script**
  (RiceSuite [#38](https://github.com/gidde032/RiceSuite/issues/38)). Every
  response carries `X-Frame-Options: SAMEORIGIN` and CSP
  `frame-ancestors 'self'`. `/cache/…` is served with
  `X-Content-Type-Options: nosniff` and CSP `default-src 'none'; sandbox`.

## [1.0.0] — 2026-09-21

First public release: the complete RiceSearcher-side v1 flow — acquire/transcribe
→ score/dedup → review/select → handoff — for local, on-demand content sourcing.
RiceSearcher never posts, publishes, or uploads content; it is local-first and
reads sources and writes local files only.

### Added

- **Acquire + transcribe (Phase 1).** `pull <url|file>` acquires a YouTube URL
  (via `yt-dlp`) or a local media file (watch-folder door), caches it
  content-addressed, and transcribes it to word-level timestamps in a local
  SQLite library. `list` / `show` inspect sources and transcripts.
- **Extract + score (Phase 2).** A heuristic prefilter shortlists candidate
  windows; an LLM (Anthropic; `claude-haiku-4-5` by default) scores and explains
  each window against a versioned **beat profile**, producing scored candidate
  slices with padded context and editable target in/out.
- **Advisory dedup (Phase 3).** Intra-source time-overlap and cross-source
  transcript-embedding similarity attach a "possible duplicate" annotation
  (`dedup` CLI, default threshold 0.65). The annotation is **advisory only** — it
  never filters, hides, blocks, or deprioritizes a slice.
- **Slate review UI + select gate (Phase 4).** `ricesearcher review` serves a
  local (`127.0.0.1`) web UI to browse moments, edit in/out anywhere within the
  source, preview the exact selection, and Select/Reject. Includes a
  media-management page (per-source delete, whole-cache clear) with two-step
  confirms. This is the human select-and-approve gate.
- **Handoff writer (Phase 5).** On select, extract exactly the reviewed interval
  (clamped to the true source extent) and write a mirrored, manifest-last
  filesystem handoff batch (schema-1 superset manifest) to
  `RICESEARCHER_HANDOFF_DIR` for RiceClipper to ingest.
- **Saved profiles (D9, ADR-002).** Many beat profiles as JSON files, one per
  file; library, dedup, review, and handoff partition by `profile_id`; sources
  are shared. A generic `example-beat` profile is seeded on first use.
- **Quality gates.** Ruff (format + lint), mypy (Python 3.12), JS syntax +
  behavior tests, and pytest with a 90% coverage floor and a pinned smoke tier,
  enforced locally and in CI.

### Safety

- No code path posts, publishes, or uploads content. Outbound network is limited
  to `yt-dlp` source acquisition and the Anthropic scoring API, both explicitly
  user-invoked. `rights_risk` is tracked per slice. See `SECURITY.md`.

[1.0.0]: https://github.com/gidde032/RiceSearcher/releases/tag/v1.0.0
