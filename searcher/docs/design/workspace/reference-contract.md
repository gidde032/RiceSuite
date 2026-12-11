# Searcher Split workspace — ratified reference contract

Ratified by Finn, 2026-10-22, including Q10B, Q11A, and the Q12 kind filter.
Finn ratified the Sources layout refresh on 2026-12-11
([RiceSuite #101](https://github.com/gidde032/RiceSuite/issues/101)).
Behavior authority: `searcher/SPEC.md §13`.
Delivery: [RiceSuite #96](https://github.com/gidde032/RiceSuite/issues/96).

The later Review playback, mark and reset controls are governed by `SPEC.md §14`
and [RiceSuite #23](https://github.com/gidde032/RiceSuite/issues/23). The frozen
comparison artifact below remains historical layout evidence, not the current
inventory of Review controls.

## Selected artifact and authority

Use **Split workspace** in `mockups/searcher-layouts.html`. Source detail and
Inspector drawer are comparison evidence only. This document amends that
artifact where the final choices or existing production styles differ, following
the suite's existing reference-plus-amendment pattern.

Frozen comparison SHA-256:
`e0497b313e66aa19dee815191d6037ab22e1f6eae2afc47c571041759b1eefe3`.

- The selected artifact owns the persistent library / full-source inspector
  composition, inline Add sources, compact expandable batch strip, timestamp
  segment form, and collapsed advanced settings.
- Canonical `ricesuite/shell/slate.css`, Searcher's existing stylesheet and
  controls, and the existing spacing-unit pattern own appearance. Do not copy
  the prototype's palette, independent spacing values, control sizes, initial
  Sources page, or 1024 px preview-only width cap into production.
- Review remains the landing page and initially shows Candidates, with kind All.
- At 900 px and above, the library and inspector share the available width,
  with 16 px horizontal insets and gap. The library is `clamp(240px, 23vw, 320px)` wide
  and scrolls independently of the inspector. Opening a row leaves the
  library in place. A title and path filter preserves the batch selection, and
  the footer reports its count even when some rows are filtered out. Opening a
  preview and selecting a source are separate actions. The footer offers
  Delete selected and Delete all. Both require confirmation. Delete selected
  applies only to the confirmed set, including any filtered-out selections.
- Below 900 px, use 8 px insets and show the library first. Opening a source
  shows a focused detail view while keeping run progress accessible. Back to
  sources restores list position and focus. Insets and gaps derive from the
  8 px `--searcher-space` unit.
- The inline intake groups local file selection and drop with the URL/path
  field. Progress sits beside the active action group on wide screens, including
  Add only and Add & score when intake is expanded. The active offline setting
  is visible beside the scoring action, and the batch reports its own mode.
  Batch details expose stop and retry. On narrow screens the actions and progress
  can stack.
- Source video uses native controls and `object-fit: contain`. On desktop the
  player uses the available inspector height with room reserved for timestamp
  controls. The inspector can scroll for short windows, expanded intake, and
  supporting details. On narrow screens the player uses a 16:9 viewing area.
  The inspector scrolls vertically through Full transcript, Segments, and
  Source details below the preview. All three sections are visible without
  expanding controls. Source details retains the reference, metadata, and
  confirmed individual source deletion.
- Keep existing Searcher review cards: two equal columns from 900 px, one below;
  within a card, stack below 500 px content width and use 34/66 above it.
- Use the existing 15 px body scale, operational Arial convention, canonical
  color roles, native form controls, visible rice-grey keyboard focus, existing
  semantic error/destructive treatments, and at least 36 px fine / 44 px
  coarse-pointer control targets. Retain full framing and current card controls.

## Review and handoff amendment

Add a **Kind** select with All, Manual, and Scored. Combine it with existing
status and source filtering. All groups manual/unscored results first in
creation order, followed by scored results ordered by score and stable
tie-breaks. Each filtered group retains its within-group order.

Saving a manual interval produces a reviewed, unselected manual segment; a
View in Review action reveals it. No numeric model score or stale-model badge
is shown for an unscored manual segment. Existing scored metadata, including
heuristic, offline, stale, rights, rationale, and duplicate annotations, remains.

Send selected remains profile-wide and independent of browsing filters. Show
the total selected count and name the count hidden by current filters. Handoff
positions follow manual creation order first, then scored descending order.
The selected set never changes solely because filters or pages change.

## Required reference and test states

- Review landing, Candidates and All status views, each Kind choice, and combined
  source/kind/status filters; no-match and empty-profile states.
- Shared source library, one/multiple batch selections, inline URL/path/file
  intake, Add only / Add & score, advanced overrides, and missing credentials.
- Full source and transcript, playhead timestamp marks, valid and invalid
  intervals, saved unselected manual segment, and View in Review.
- Batch active, source failure, scoring-only retry, stop-after-current, a changed
  visible profile with the original run profile retained, response/read loss,
  and an expired/restarted run without automatic replay.
- Missing and unsupported media, long titles/transcripts, selected and terminal
  handoff cards, advisory duplicate flags, and destructive confirmations.
- Wide split, 899/900 px boundary, narrow library/detail/back, and fine/coarse
  pointer focus and targets. Verify 320, 390, 768, 899, 900, 1024, 1366, 1440,
  and 1920 px widths at the heights in the implementation plan.

Computed styles and geometry are mandatory acceptance evidence; screenshots of
the production fixture pages supplement them. The old comparison's sample
processing transitions are illustrative and are not the production behavior.
