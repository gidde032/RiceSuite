# RiceSearcher

The content-sourcing pillar of RiceSuite: the **Search** tab. For daily use,
run `rice` from the suite root (see the [RiceSuite README](../README.md)). The
sections below cover this pillar alone.

On-demand pull discovery +
transcript-driven extraction into a scored, moment-deduplicated candidate-slice
library, handed off to RiceClipper for rendering. **Never posts, publishes, or
uploads content; local-first.** See [SPEC.md](SPEC.md) (decisions D1–D9) and
[ADR-001.md](ADR-001.md) (the three-pillar boundary).

> Status: **in use as part of RiceSuite.** The full flow is available:
> acquire/transcribe → score/dedup → review/select → handoff. See
> [CHANGELOG.md](CHANGELOG.md) for changes and
> [RiceSuite Issues](https://github.com/gidde032/RiceSuite/issues) for planned
> work.

## How it works

```
pull ──► score ──► dedup ──► review ──► handoff ──► RiceClipper
(fetch +   (online: discovery + (advisory   (you select   (clip files +
 transcribe) boundary refine +  flags)      and trim)     manifest.json)
             exact score;
             --offline: heuristic)
```

1. **Acquire and transcribe (`pull`).** A YouTube URL is downloaded with `yt-dlp`.
   A local media file (`.mp4 .mov .mkv .webm .m4a .mp3 .wav .aac`) is used as-is.
   Either way the media is copied into a content-addressed cache, transcribed
   locally with word-level timestamps by `faster-whisper`, and stored as a
   *source* in a local SQLite library. The source id is the media's content hash,
   so pulling the same bytes again refreshes the same row.
2. **Extract and score (`score`).** A model reads the whole transcript as short
   timestamped references and proposes complete moments for the chosen **beat
   profile** (a transcript over the 60,000-byte request budget, or a failed full
   request, uses overlapping 480 s sections). A second request per moment checks
   its opening, setup, payoff, and ending and returns exact word boundaries. If
   that check fails or needs more context, the original interval stays and the
   card shows "needs review". The Anthropic API then scores each exact final
   interval from 0 to 1 and gives a one-sentence rationale. Clips can be short;
   about 90 s is a soft target and 180 s is the automatic ceiling. With `--offline`, no
   model is used: a heuristic prefilter splits the transcript into utterances (a
   silence over 1.2 s ends one), merges them into windows of 12–45 s, ranks them
   by the profile's keywords, questions, laughter, exclamations, and length fit,
   and the heuristic score becomes the slice score, recorded as scored by
   `heuristic-offline`. Each result is stored as a *candidate slice* with 2 s of
   padding metadata for review context; handoff never exports the padding. Re-scoring replaces a source's
   untouched candidates and never overwrites a slice you have already reviewed.
3. **Advisory dedup (`dedup`).** Flags slices that overlap by at least half in the
   same source, or whose transcripts embed similarly across sources (cosine
   similarity ≥ 0.65 by default, using a local `sentence-transformers` model). The
   flag is **advisory only**. It never hides, removes, or reorders a slice.
4. **Review (`review`).** A local web UI is the human select-and-approve gate. You
   browse the scored moments, set the exact in/out anywhere within the source
   (type it, or **Mark start / Mark end** at the playhead), preview it with or
   without ±10 s of context, and Select or Reject. Nothing is selected automatically.
5. **Hand off (`handoff`, or *Send selected → RiceClipper* in the UI).** Cuts
   exactly the reviewed interval from each selected slice with `ffmpeg` and writes
   one batch directory for RiceClipper to pick up. See
   [Output: the RiceClipper handoff](#output-the-riceclipper-handoff).

Every slice records its profile id and version, the scorer model, and a
`rights_risk` (`low` for local files, `med` for YouTube). Source material is
usually copyrighted, so keep it off public surfaces.

**Profiles** partition the library. Sources are shared, but each profile keeps
its own scored slices, dedup flags, review state, and handoffs. That is why
`score`, `slices`, `dedup`, and `handoff` all require `--profile`.

## Requirements

- **Python 3.11 or newer** (`requires-python = ">=3.11"`). CI runs every gate on
  3.12, the reference version. A second CI job runs the tests on 3.14 and checks
  that the runtime pins resolve there. The full dependency set has also been
  installed and tested locally on 3.14. Every native dependency publishes wheels
  for 3.11 and 3.13, but CI does not test those versions.
- **`ffmpeg` and `ffprobe`** on your `PATH`. yt-dlp needs ffmpeg to merge
  YouTube's separate video and audio streams, and `handoff` needs both to cut and
  measure clips. `pull` uses `ffprobe` to read a local file's duration.
  faster-whisper decodes audio with its own bundled FFmpeg libraries. Install
  with `brew install ffmpeg` (macOS) or `sudo apt install ffmpeg`
  (Debian/Ubuntu).
- **Node.js 18+**, only for running the review UI's JavaScript tests.
- **Disk space.** The virtual environment is about 1.3 GB because
  sentence-transformers pulls in PyTorch. On first use, models download to the
  Hugging Face cache (`~/.cache/huggingface`, or set `HF_HOME` to move it): the
  Whisper model on the first `pull` (the default `small` is about 480 MB, `tiny`
  about 75 MB), and the ~90 MB embedding model on the first `dedup` run that has
  scored slices to compare.
- **An Anthropic API key**, needed only for LLM scoring. `score --offline` runs
  without one.

## Install

```bash
git clone https://github.com/gidde032/RiceSuite.git
cd RiceSuite
python3 -m venv .venv            # Python >= 3.12
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt     # full runtime, including optional heavy adapters
pip install -r requirements-dev.txt # ruff, mypy, pytest (for the gates)
pip install -e . -e searcher        # suite modules + `ricesearcher` command
cd searcher
ricesearcher --help
```

The shared `ricesuite` package must be installed even when running Searcher
alone from this monorepo. The core package imports heavy adapters (yt-dlp,
faster-whisper, sentence-transformers) lazily; the gates need only
`requirements-dev.txt`, while `pull` and `dedup` need the full runtime.

## Configure

Everything is set through environment variables. You can export them, or put
them in a `credentials.env` file (gitignored). Start from the template:

```bash
cp credentials.env.example credentials.env   # then edit it
```

RiceSearcher reads `credentials.env`, then `.env`, **from the current working
directory** each time a command starts. Run commands from the directory that holds
the file. A variable already exported in your shell always wins over the file.
A value in either file counts as set, exactly like an export, including the
path variables below. `rice start` never reads these files.

| Variable | Default | Purpose |
| --- | --- | --- |
| `ANTHROPIC_API_KEY` | *(none)* | Required by `score` (not `score --offline`). Nothing else calls a paid API. |
| `RICESEARCHER_SCORER_MODEL` | `claude-haiku-5-5` | Scorer model (lowest cost). `score --model` overrides it. |
| `RICESEARCHER_DATA_DIR` | `~/.ricesearcher` | Library (`library.sqlite3`), media cache (`cache/`), and profiles. |
| `RICESEARCHER_PROFILES_DIR` | `<data_dir>/profiles` | Where profile JSON files live. |
| `RICESEARCHER_HANDOFF_DIR` | `~/ricesearcher-handoff` | Where handoff batches are written for RiceClipper. |
| `RICESEARCHER_EMBED_MODEL` | `all-MiniLM-L6-v2` | sentence-transformers model used by `dedup`. |

If the data or handoff path is not set by the shell, `credentials.env` or
`.env`, it comes from `ricesuite.env` and the suite data location, exactly as
`rice start` passes it: `~/.ricesuite/searcher` and
`~/.ricesuite/handoff/searcher-to-clipper` after `rice data cutover` or on a
fresh install, `~/.ricesearcher` and `~/ricesearcher-handoff` on a legacy one.
A blank value counts as unset, but a blank shell export still masks a value in
`ricesuite.env`, as it does under `rice start`. `ricesuite.env` may also set
`RICESEARCHER_PROFILES_DIR`, and it applies even when both paths are set.
`rice data location` prints the paths in use.

To try RiceSearcher without touching a real library, your profiles, or
RiceClipper's inbox, point all three directories somewhere disposable first
(`ricesuite.env` may file a profiles directory that would otherwise apply):

```bash
export RICESEARCHER_DATA_DIR=/tmp/rs-trial/data
export RICESEARCHER_HANDOFF_DIR=/tmp/rs-trial/handoff
export RICESEARCHER_PROFILES_DIR=/tmp/rs-trial/profiles
```

## First run

Start with a local file. The whole flow below runs without an API key, and
`score --offline` makes no network call. `pull` and `dedup` load their models
from the Hugging Face Hub. The models download on first use (Whisper on the first
`pull`, the embedding model on the first `dedup` with slices), and later loads
still check the Hub for updates. Once both are cached, `export HF_HUB_OFFLINE=1`
keeps the whole flow off the network:

```bash
ricesearcher profiles                        # seeds and lists the bundled `example-beat` profile
ricesearcher pull ./interview.mp4 --model tiny   # small, fast model for a first try
ricesearcher list                            # note the 12-character source id
ricesearcher show <id-or-prefix>             # print the transcript
ricesearcher score <id-or-prefix> --profile example-beat --offline   # heuristic-only, no API key
ricesearcher slices --profile example-beat   # score, offl marker, dup flag, rights_risk, source title, window, text
ricesearcher dedup --profile example-beat    # optional; first run with slices downloads the embedding model
ricesearcher review                          # open http://127.0.0.1:8765, Select some slices
ricesearcher handoff --profile example-beat  # or use the UI's "Send selected → RiceClipper"
```

Offline slices are ranked by the heuristic prefilter only: keyword hits, length
fit, questions, laughter, and exclamations. The ranking is coarse. Their rationale
says "not LLM-scored", `slices` marks them `offl`, the review UI shows an
*offline score* badge, and the handoff manifest records
`"scorer_model": "heuristic-offline"`. They go through the same select gate and
handoff as LLM-scored slices. Heuristic and LLM scores are on different scales
but sort together, so avoid mixing both in one profile. A fix for the ordering
is tracked in [#5](https://github.com/gidde032/RiceSearcher/issues/5).

For real scoring, set `ANTHROPIC_API_KEY` and run `score` without `--offline`.
Re-scoring replaces the source's untouched offline candidates with LLM-scored
ones. Slices you have already reviewed, selected, or rejected are kept.

A source shorter than 12 s is still scored, but its window ranks lower in the
prefilter. A source with no transcribed words (silence, music only) scores 0
slices.

## Usage

```bash
# Quote YouTube URLs — the `?` in a URL is a shell glob character (zsh will
# otherwise error "no matches found" before the command even runs):
ricesearcher pull "https://www.youtube.com/watch?v=VIDEO_ID"
ricesearcher pull "https://youtu.be/VIDEO_ID"     # short form also works
ricesearcher pull ./interview.mp4                 # local file (watch-folder door)
ricesearcher pull ./interview.mp4 --model medium  # any faster-whisper size (default: small)
ricesearcher list                                 # list library sources
ricesearcher show <id-or-prefix>                  # print a source's transcript
ricesearcher profiles                             # list saved profiles and their counts
ricesearcher score <id-or-prefix> --profile ID    # extract + LLM-score under one profile
ricesearcher score <id-or-prefix> --profile ID --model claude-sonnet-5-5  # pricier scorer
ricesearcher score <id-or-prefix> --profile ID --offline  # heuristic-only; no API key or network
ricesearcher slices --profile ID [--source ID]    # list scored candidate slices in a profile
ricesearcher dedup --profile ID [--threshold 0.65]  # advisory possible-duplicate flags
ricesearcher review [--host 127.0.0.1|localhost] [--port 8765]  # Slate web UI: the select-and-approve gate
ricesearcher handoff --profile ID                 # write a profile's selected slices as a batch
```

`python -m ricesearcher <cmd> …` works identically. Every command exits `0` on
success and `2` with a one-line `error:` message on failure.

### Beat profiles

A profile is a JSON file named `<id>.json` in the profiles directory. The id must
be lowercase letters, digits, and hyphens, up to 40 characters. The first
`profiles` or `score` run seeds `example-beat.json`. To make your own, copy it
within the profiles directory (`rice data location` shows the data directory;
profiles live in its `profiles/` unless `RICESEARCHER_PROFILES_DIR` says
otherwise) and edit it:

```bash
cd <profiles_dir>
cp example-beat.json my-beat.json
```

```json
{
  "version": "2026-09-22",
  "name": "my-beat",
  "brief": "What makes a moment clippable for this beat (sent to the scorer).",
  "keywords": ["words", "that", "boost", "the prefilter"],
  "positive_examples": ["A short description of a good clip."],
  "negative_examples": ["A short description of a bad clip."]
}
```

`version`, `name`, and `brief` are required. The three lists are optional. The
`version` string is stamped on every slice the profile scores, so bump it when you
change the brief. `profiles` skips a malformed file with a warning.

### The review UI

`ricesearcher review` serves the local workspace at http://127.0.0.1:8765.
Review opens with Candidates and Kind All. Sources offers inline URL/path intake
or a local file picker/drop area. **Clear file selection** removes those pending
files without changing typed URLs or paths. **Add only** acquires and transcribes;
**Add & score** also scores under the chosen profile. Advanced settings retain
the CLI's transcription model (`small`), scoring override/offline choice, and
duplicate threshold (`0.65`). Source media and transcripts are shared; segments
and every review, scoring, duplicate, and handoff operation belong to a profile.

Open a source for native full-source playback and its full transcript. Mark start
and end from the playhead or type seconds, preview the interval, then **Save manual
segment**. It is reviewed and unselected, with no model score. **View in Review**
reveals it; Select and Send selected remain deliberate actions. Manual segments
and saved human window edits survive re-scoring, even after **Reset status**.
**Reset bounds** restores the original suggested/created interval without
changing review status, reloading media or clearing re-score protection. Originals
survive edits and reloads; this action is unavailable for older edited segments
whose originals cannot be recovered. **Preview ±10s** uses the current
visible in/out fields, including valid edits after a failed save. **Preview window**
sits between Reset bounds and Preview ±10s and plays just that visible interval
from start to end without saving or reloading the player. Browsing combines
status, source, and All/Manual/Scored filters. Manual segments appear first by
creation time; scored segments follow by descending score. **Send selected** sends
the entire selected profile, including items hidden by filters, in that same order.

One processing batch runs serially while the Searcher process stays running.
Navigation, refresh, and browser closure do not stop it. The strip names the
original profile and actual stages. **Stop after current source** finishes the
current item and leaves the rest unstarted; reselect unstarted browser files
to add them later. **Retry failed work** is explicit and
reuses retained acquisition/transcription; a duplicate-check failure does not
remove successful scores. A lost response only observes the attempt. Restarting
the process forgets run observations and never resumes work: inspect retained
sources, then explicitly score or add unfinished sources again. At most 32
process-local observations are retained; this is not a durable queue or history.
Browser intake staging lives inside the local cache. A retained failed acquisition
keeps its input for explicit retry; successful acquisition uses its durable source
checkpoint. Unstarted uploads are discarded after Stop, orphaned intake is removed
on process startup, and **Delete all** includes intake bytes.

The Sources library filters by title or path without dropping batch selections.
Source details offers confirmed single-source deletion. The library footer offers
**Delete selected**, which confirms the exact selected set, including sources
hidden by the filter, and **Delete all** for whole-cache cleanup.
Cleanup is held while a processing batch is active; stop and wait before purging.
Missing or unsupported browser media receives a playback error; automatic format
conversion is excluded. Profiles lists and switches profiles without editing them.
The workspace only transfers browser files to this local application. It never
posts or publishes. Keep it on `127.0.0.1`; foreign hosts and cross-origin changes
are refused (RiceSuite SPEC FR-3).

## Output: the RiceClipper handoff

Each handoff writes one batch under `RICESEARCHER_HANDOFF_DIR`:

```
<RICESEARCHER_HANDOFF_DIR>/
  batch_20260922_181500_a1b2c3/
    clip_1.mp4
    clip_2.mp4
    manifest.json      # written last, by atomic rename
```

`manifest.json` (schema version 1, `"producer": "ricesearcher"`) lists each clip
with its source reference and title, the source window it was cut from, its
duration, the transcript text inside the window, and the score, rationale,
scorer model (`heuristic-offline` for offline slices), `rights_risk`, and
profile id and version. Manual clips carry `"origin": "manual"`, `"score": null`,
and an empty scorer name; existing scored manifests keep their meaning. RiceSearcher only ever writes new
batch directories. A batch is complete only once `manifest.json` exists, so a
reader never sees a half-written batch.

RiceClipper picks batches up from its Searcher inbox, `RICECLIPPER_SEARCHER_INBOX`.
`rice start` sets both ends of this stage to the path `rice data location`
reports. RiceClipper transcribes and renders the clips. If you run either pillar
outside `rice start` and change either setting, set the other to the same path.
Don't point `RICESEARCHER_HANDOFF_DIR` at `~/riceclipper-handoff`. That is
RiceClipper's output to RicePoster. See
[`docs/integration/riceclipper-pickup-plan.md`](docs/integration/riceclipper-pickup-plan.md).

Handed-off slices are marked in the library. A failed handoff leaves no partial
batch, and the slices stay selected so you can retry.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `zsh: no matches found: https://…?v=…` | Quote the URL. `?` is a shell glob character. |
| `error: no acquirer can handle: '…'` | The path doesn't exist, or the file extension isn't one of the supported media types, or the text doesn't look like a URL. |
| `pull` of a URL fails asking for ffmpeg, or `handoff` fails with `No such file or directory: 'ffmpeg'` / `'ffprobe'` | Install ffmpeg (see [Requirements](#requirements)). Local files still pull without `ffprobe`, but record a duration of 0. |
| `error: pull failed: no decodable audio stream in …` | The file has no audio track. Transcription needs audio. |
| `ModuleNotFoundError: No module named 'faster_whisper'` / `'yt_dlp'` / `'sentence_transformers'` | Run `pip install -r requirements.txt` in the active venv. |
| `Warning: You are sending unauthenticated requests to the HF Hub` | Harmless. It appears during the one-time model download. |
| `error: scoring failed: ANTHROPIC_API_KEY is not set; …` | Export the key, or add it to `credentials.env` and run from the directory that holds that file. To try the flow without a key, use `score --offline`. |
| `score` fails with `… not allowed with argument --model` (or `--offline`) | `--offline` doesn't use a model. Drop one of the two flags. |
| `error: scoring failed: Error code: 401 … authentication_error …` | The key was sent but rejected. Check for a typo, a revoked key, or the template's `sk-ant-...` placeholder left in `credentials.env`. |
| `score` reports `scored 0 slices` | The transcript is empty. Check it with `show`: `(no transcript)` means Whisper heard no speech. |
| `error: profile 'x': … No such file or directory` | There is no `x.json` in the profiles directory. Run `ricesearcher profiles` to see what exists. |
| `review` fails with `address already in use` | Another process has port 8765. Use `ricesearcher review --port 8766`. |
| RiceClipper doesn't see a batch | Check that `RICESEARCHER_HANDOFF_DIR` and RiceClipper's `RICECLIPPER_SEARCHER_INBOX` are the same path, and that the batch has a `manifest.json`. |
| `ricesearcher: command not found` | Activate the venv (`source .venv/bin/activate`) and run `pip install -e .`. |

## Development

```bash
ruff format --check . && ruff check . && mypy && pytest
for f in ricesearcher/web/static/*.js; do node --check "$f"; done
node --test tests/js/*.test.js
pytest -m smoke --no-cov  # fast five-test feedback tier
# From the suite root, with requirements-dev.txt installed:
python -m playwright install --with-deps chromium
python scripts/check_searcher_workspace_browser.py
```

Gates: Ruff (format + lint), mypy for the production package targeting Python
3.12, JS syntax and behavior tests, pytest with a 90% coverage floor, and a pinned
smoke tier. Mypy uses standard checking of annotated functions; missing-import
exceptions are limited to the three optional heavy adapters. The tests use fakes
for yt-dlp, Whisper, the scorer, and the embedder, so they need no network, API
key, or model downloads. See [CLAUDE.md](CLAUDE.md) for the operating rules and
hard safety boundary.

## Security & responsible use

RiceSearcher is local-first and **never posts, publishes, or uploads content**.
The only outbound calls are user-invoked `yt-dlp` acquisition, the Anthropic
scoring API (never with `score --offline`), and one-time model downloads from the Hugging Face Hub. Keep the
review server on `127.0.0.1`, never commit API keys, and mind the rights of
copyrighted source material. See [SECURITY.md](SECURITY.md).

## License

Released under the [MIT License](LICENSE).
