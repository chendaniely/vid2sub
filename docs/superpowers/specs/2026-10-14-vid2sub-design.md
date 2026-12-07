# vid2sub: design

**Status:** spec written 2026-10-14; spec and the Phase 2–4 plans approved 2026-10-25, after the
plan-driven-development kickoff on `phase-2` · Phase 1 (M1) merged `95ebb90` 2026-10-15 · Phase 2
(M2) planned · Phase 3 (M3) planned · Phase 4 (M4) planned

Written 2026-10-14 from a brainstorming session with Dan and a five-reviewer design council the
same day (§27). Every decision up to the adoption of plan-driven-development is dated and
attributed in the decision log (§28); Dan's decisions since are under Revisions, below. Things
that could not be verified while designing are listed in §29; each one is checked in the
milestone that first depends on it.

vid2sub turns a video, a local file or a YouTube URL, into subtitle files: it extracts the
audio, transcribes it with timestamps in the video's language, optionally translates it, and
writes SRT (and optionally ASS) next to the video. A browser UI plays the video with the
subtitles and edits them. All the work runs on the user's own machine, or on models the user
runs themselves, such as Dan's DGX Spark; OpenAI is an opt-in fallback.

## Outline

Each milestone of §25 is a phase (Dan, 2026-10-23, [Q&A item 6](2026-10-14-vid2sub-qa.md)).

| Phase | Goal | Done means |
|---|---|---|
| 1 (M1): the CLI, end to end | `vid2sub run` turns a video, a folder or a YouTube link into subtitles next to it, in its language and in English | merged `95ebb90` 2026-10-15; its exit test (S01–S05) runs as Phase 2's first task ([Q&A item 7](2026-10-14-vid2sub-qa.md)) |
| 2 (M2): the editor | `vid2sub serve` with every web security rule, and an editor to fix, retranslate and save | M1's exit test has passed; an M1 episode is opened, fixed, retranslated where stale and saved; an SRT edited in another editor comes back as an external version |
| 3 (M3): adding, reviewing, every platform | add, review and run seasons from the app, on macOS, Windows and Linux | a season folder is added, reviewed and run unattended; the Windows and Linux path passes CI and one manual run |
| 4 (M4): Pages and releases | the no-install editor on Pages, releases, and the install index | on Pages in Chrome, a local folder is opened, edited and saved next to the video; in Safari, edited and downloaded; vid2sub installs from the index on a clean machine |

The diagrams are in [`docs/architecture.md`](../../architecture.md).

## Scenarios

Status: **planned**, not built yet; **built**, its task closed and its proof passes; **verified**,
checked for real, by Dan or a live test. Phase 1 was built before this table existed, so its rows
cite the M1 plan's tasks (`docs/superpowers/plans/2026-10-14-vid2sub-m1-cli.md`). A later
phase's rows name the phase; each task's close fills in its task numbers and the proof's real
test names.

| ID | Situation | Expected | Phase and task | Proof | Status |
|---|---|---|---|---|---|
| S01 | `vid2sub run` on a Cantonese episode with `--from yue --to en` | `.zh-HK.srt` in Traditional characters and `.en.srt` next to the video; the English is watchable in Plex | Phase 1, Tasks 31–32; checked in Phase 2's first task | `tests/test_pipeline.py::test_cantonese_is_written_in_traditional_characters_as_zh_hk`; the exit test | built |
| S02 | `vid2sub run` on a Japanese episode with detection on and `--to en` | `.ja.srt`, `.en.srt` and a sidecar next to the video; the English is watchable in Plex | Phase 1, Tasks 31–32; checked in Phase 2's first task | `tests/test_pipeline.py::test_a_japanese_episode_gets_japanese_and_english_subtitles_and_a_sidecar`; the exit test | built |
| S03 | `vid2sub run` on an English YouTube link with `--to none` | the download and its `.en.srt` land in the YouTube folder under a safe name | Phase 1, Tasks 24, 32; checked in Phase 2's first task | `tests/test_youtube.py`; the exit test | built |
| S04 | `vid2sub run` on a season folder, then the same command with `--skip-existing` | every episode is done unattended; the second run does nothing and exits 0 | Phase 1, Tasks 31–32; checked in Phase 2's first task | `tests/test_pipeline.py::test_a_second_run_with_skip_existing_does_nothing`; the exit test | built |
| S05 | `.zh-CN`, `.zh-TW`, `.zh-HK`, `.ja` and `.en` subtitles next to a video | Plex and Jellyfin each show the right language | Phase 1, Task 8; checked in Phase 2's first task | `tests/test_naming.py`; the exit test | built |
| S06 | a key value pasted into `vid2sub.toml` | refused at load, naming the field and never echoing the value | Phase 1, Task 17 | `tests/test_config.py::test_a_key_value_is_refused_without_echoing_it` | built |
| S07 | a run that would use a cloud model, without `--allow-cloud` | refused before anything is sent | Phase 1, Task 25 | `tests/test_clients.py::test_a_cloud_model_is_refused_unless_the_run_allows_it` | built |
| S08 | the Spark becomes unreachable during a run | vid2sub waits and carries on, never falling back to another model or the cloud; still down after `--wait-on-connection`, it exits 75 and says how to resume | Phase 1, Tasks 31–32 | `tests/test_pipeline.py::test_an_unreachable_spark_never_falls_back_to_the_cloud_even_when_allowed`; `tests/test_cli_run.py::test_a_connection_that_stays_down_exits_75_and_says_how_to_resume` | built |
| S09 | an endpoint answers with a redirect | it isn't followed: no audio or key goes to another origin | Phase 1, Task 26 | `tests/test_endpoint_engine.py::test_a_redirect_is_never_followed` | built |
| S10 | a video whose title is in its metadata | each upload is `chunk-NNNN.flac` with no metadata tags | Phase 1, Tasks 21, 25 | `tests/test_decode.py::test_an_encoded_chunk_is_flac_with_no_metadata_even_when_the_video_has_a_title`; `tests/test_clients.py::test_a_chunk_names_its_upload_and_encodes_once` | built |
| S11 | an MKV whose audio starts after its video | cue times are on the player's timeline | Phase 1, Tasks 19, 31 | `tests/test_pipeline.py::test_cues_follow_an_audio_delay` | built |
| S12 | a subtitle file vid2sub didn't write, or one edited since it did | never overwritten; the CLI needs `--overwrite-foreign` | Phase 1, Task 28 | `tests/test_store.py::test_someone_elses_subtitle_file_is_never_overwritten` | built |
| S13 | two writers append to one sidecar at once | both writers' records are kept | Phase 1, Task 28 | `tests/test_store.py::test_a_concurrent_writer_is_merged_not_lost` | built |
| S14 | a sidecar with a line vid2sub can't parse, other than a truncated last line | the write stops, the file is left alone, and the user is told | Phase 1, Tasks 9, 28 | `tests/test_store.py::test_a_sidecar_vid2sub_cant_read_is_never_overwritten` | built |
| S15 | `vid2sub import` of an SRT in GBK, Big5 or Shift-JIS | it becomes the source track and can be translated | Phase 1, Tasks 7, 33 | `tests/test_store.py::test_importing_a_legacy_encoded_srt_makes_it_the_source` | built |
| S16 | `vid2sub translate --stale-only` after the source track changed | only the stale cues are translated again; an edited translation is kept | Phase 1, Task 33 | `tests/test_cli_more.py::test_translate_stale_only_redoes_only_what_changed` | built |
| S17 | `vid2sub run --json`, or any log line | never a title, path, token or key | Phase 1, Tasks 16, 32 | `tests/test_cli_run.py::test_run_json_reports_progress_and_results_without_titles` | built |
| S18 | Whisper writes a known closing phrase over music | the cue is flagged `halluc`, never deleted | Phase 1, Task 6 | `tests/test_build.py::test_a_known_hallucination_is_flagged_not_deleted` | built |
| S19 | Whisper hears `zh` in a Chinese episode | detection asks "Mandarin or Cantonese?"; unattended, `--on-uncertain` decides | Phase 1, Task 30 | `tests/test_detect.py::test_whisper_hearing_chinese_asks_mandarin_or_cantonese` | built |
| S20 | `vid2sub doctor` | tools, versions and endpoints, with keys by presence only | Phase 1, Task 34 | `tests/test_doctor_config.py::test_doctor_reports_keys_by_presence_only` | built |
| S21 | the real Spark's whisper.cpp and Gemma 4 | whisper.cpp's words parse with times; Gemma answers the batch schema with the batch's ids | Phase 1, Task 36 | `tests/test_live_spark.py`, passed 2026-10-15 (§29) | verified |
| S22 | a Cantonese episode through the Spark's Qwen3-ASR and forced aligner (local-ai's speech service), on a run that names it | timed words with the text's punctuation attached; when the Spark is down, no fallback | Phase 2, Task 20 | `tests/test_speech_service.py` on the documented shape and an answer recorded from the service (2026-12-07); `tests/test_endpoint_engine.py::test_chinese_the_speech_service_hears_is_mandarin_not_whispers_ambiguous_zh`; `tests/test_pipeline.py::test_a_speech_service_that_is_down_never_holds_up_a_run_that_doesnt_name_it`, `…::test_a_run_that_names_the_speech_service_waits_for_it_and_never_takes_another_model`, `…::test_a_named_speech_service_that_drops_mid_run_is_waited_for_and_never_swapped`; `tests/test_live_speech.py` (`VID2SUB_LIVE_SPEECH=1`), passed 2026-12-07 | built |
| S23 | `vid2sub serve` | binds `127.0.0.1` only and opens the browser through the token redirect; the token never reaches a log or `ps` | Phase 2 | `tests/test_cli_serve.py`, `tests/test_web_app.py`, `tests/test_web_auth.py` | built |
| S24 | a page on another local port calls the app or opens its websocket | refused: no cookie, no access; a wrong Host gets 400; a wrong Origin closes the websocket with 1008 | Phase 2 | `tests/test_web_guards.py`, `tests/test_web_auth.py` | built |
| S25 | a GET request, or a write that isn't same-origin JSON | a GET never writes anything or starts a process; the write is refused | Phase 2 | `tests/test_web_guards.py`, `tests/test_web_app.py`, `tests/test_web_server.py` | built |
| S26 | a subtitle with `<script>` or ASS overrides, or a hostile file name or YouTube title | shown as plain text; the CSP blocks any script; the caption overlay renders `<i>` only | Phase 2 | Playwright with hostile fixtures (`tests/e2e/test_shell.py`, `tests/e2e/test_editor_view.py`: `test_hostile_subtitles_show_as_plain_text_and_the_overlay_renders_only_italics` and `test_a_hostile_file_name_shaped_like_a_youtube_title_shows_as_plain_text_and_runs_nothing`) | built |
| S27 | an M1 episode opened in the editor | the video plays with captions; the cue list follows playback; the spoken word is highlighted | Phase 2 | `tests/e2e/test_editor_view.py`; the exit test | built |
| S28 | a source cue edited, split, merged, nudged, inserted or deleted, then undone | the pure `subs.edit` rules apply; translations re-point and are flagged (§13.5) | Phase 2 | `tests/test_edit.py; tests/e2e/test_editing.py` | built |
| S29 | Save | an editor rendition, a head and projection records are appended, then only vid2sub's files are rewritten | Phase 2 | `tests/test_backend_save.py; tests/e2e/test_saving.py; the exit test` | built |
| S30 | Retranslate stale, from the editor | only the stale cues change; edited translations are kept | Phase 2 | `tests/test_backend_retranslate.py; tests/e2e/test_retranslate.py; the exit test` | built |
| S31 | the SRT edited in another editor, then the episode reopened | the change comes back as an `external` version and becomes the head, and the editor says so | Phase 2 | `tests/test_backend_open.py::test_an_outside_edit_comes_back_as_the_head_and_the_editor_says_so; tests/e2e/test_saving.py; the exit test` | built |
| S32 | two tabs, or a tab and a CLI job, save the same episode | nothing is lost; a track that diverged shows both versions for the user to pick | Phase 2 | `tests/test_backend_save.py; tests/e2e/test_saving.py` | built |
| S33 | Enter pressed to commit a Japanese or Chinese IME candidate | the candidate is committed and no editor action fires | Phase 2 | `tests/e2e/test_editing.py` (a composition through Chromium's CDP `Input.imeSetComposition`) | built |
| S34 | the tab crashes with unsaved edits | the `localStorage` draft is offered back; closing with unsaved edits warns first | Phase 2 | `tests/e2e/test_saving.py` | built |
| S35 | the settings drawer | endpoints and models read-only, with Test; a typed key only for an `allow_typed_key` endpoint, shown back only as "key entered for this session" | Phase 2 | `tests/test_web_settings.py; tests/e2e/test_settings.py` | built |
| S36 | the minimal Jobs page, paths typed into a box | per-stage and per-chunk progress; Cancel stops between chunks | Phase 2 | `tests/test_jobs.py; tests/test_web_jobs.py; tests/e2e/test_jobs.py` | built |
| S37 | the editor by keyboard alone, or with a screen reader | every action reachable, focus visible, `aria-current` on the current cue, job progress announced politely | Phase 2 | `tests/e2e/test_editor_view.py; tests/e2e/test_editing.py; tests/e2e/test_jobs.py` | built |
| S38 | Add, through the in-app file browser | home and mounted volumes; folders, videos and subtitles only; dotfiles and credential folders hidden; a season sorted by `SxxEyy` | Phase 3 | `tests/test_browse.py` | planned |
| S39 | Add, with a YouTube link and **keep video** ticked | the whole video lands in the YouTube folder | Phase 3 | Playwright | planned |
| S40 | Review after adding a season | the first two files are sampled; each row suggests models; "apply to all" works; **Allow cloud** starts unticked every time | Phase 3 | `tests/test_review.py`; Playwright | planned |
| S41 | the tunnel drops while the queue runs | the whole queue pauses with Resume, which restarts from the failed chunk | Phase 3 | `tests/test_jobs.py` | planned |
| S42 | the queue runs overnight | the machine stays awake until the queue finishes | Phase 3 | `tests/test_awake.py` | planned |
| S43 | an MKV with AC-3 audio opened in the editor | the playback audio (AAC stereo `.m4a`, made on demand) plays straight away ([Q&A item 13](2026-10-14-vid2sub-qa.md); the preview copy is S63) | Phase 2 | `tests/test_playback.py`; `tests/e2e/test_editor_view.py` (the playback audio in the browser); Playwright; the exit test | planned |
| S44 | the Models page | the catalog, each model marked usable now or why not | Phase 3 | Playwright | planned |
| S45 | `faster-whisper` on Windows and Linux | transcribes on CPU, or on NVIDIA with cuBLAS 12; CI passes on all three systems | Phase 3 | CI; one manual run | planned |
| S46 | `vid2sub cache clear`, or the cache past `cache_max_gb` | cleared; the least recently used goes first ([Q&A item 13](2026-10-14-vid2sub-qa.md): with the playback audio) | Phase 2 | `tests/test_cache.py` | built |
| S47 | Pages in Chrome: a local folder opened, edited and saved | saved next to the video through File System Access, the sidecar re-read first | Phase 4 | the Pages Playwright test; the exit test | planned |
| S48 | Pages in Safari | edited, then the subtitle files and the sidecar downloaded | Phase 4 | the exit test | planned |
| S49 | the Pages editor put inside a frame, or reaching for the network | it refuses to run in a frame and requests nothing outside its own files | Phase 4 | the Pages Playwright test (`Watch`) | planned |
| S50 | the demo on Pages | the public-domain clip plays with its canned sidecar and its translation | Phase 4 | the Pages Playwright test | planned |
| S51 | `uv tool install 'vid2sub[mac]' --index https://chendaniely.github.io/vid2sub/simple/` on a clean machine | the latest release installs, frontend included | Phase 4 | the post-deploy smoke job; the exit test | planned |
| S52 | a `v*` tag pushed | a GitHub Release with the wheel and sdist (`www/` inside) and attestations; the index lists it with `#sha256=` | Phase 4 | the `release.yml` and `pages.yml` runs | planned |
| S53 | the `subs/` tests run inside Pyodide 0.27.7 | they pass | Phase 4 | CI's `pyodide` job | planned |
| S63 | **Make preview copy** on a video the browser can't play | an H.264 480p MP4 with AAC stereo, from a hardware encoder when there is one, else `libx264 -preset veryfast`, plays in the editor | Phase 3 | `tests/test_preview.py`; Playwright | planned |
| S66 | `vid2sub run` on an episode, in a terminal | a bar per file, redrawn in place: stage, chunk or batch n/N, elapsed, speed (× real time), time left; plain lines when not a terminal; `--json` unchanged | Phase 2, Task 25 | `tests/test_cli_progress.py` | built |
| S68 | an English item longer than two lines, spread over source cues more than a second apart, or over 7 s | split back over its source cues at sentence and clause breaks, each part timed to its own cue, every cue within §12.2's rules, except text with nowhere to break (one cue over its span, flagged `duration`) and a one-cue part too long for two lines (wrapped into more lines, never cut) | Phase 2, Task 26 | `tests/test_translate_split.py` | built |
| S69 | dialogue under music in a drama | found by the detector's measured default threshold; `vid2sub.toml`'s `vad_threshold` and `--vad-threshold` change it | Phase 2, Task 27 | `tests/test_vad_threshold.py`; the measurement on E01 (Task 27's Why) | built |

### Later

| ID | Situation | Expected | Kind | Why it waits |
|---|---|---|---|---|
| S54 | the Pages UI drives the local engine ("B") | pairing approved on the local machine, its own origin, the versioned JSON API (§3.3, §6.10) | end | Dan wants it if it can be made to work; not in v1 |
| S55 | `vid2sub compare` against an episode corrected in the editor | each model scored against the corrected cues | optional | needs the editor (Phase 2) and corrected episodes |
| S56 | a dedicated translation model (TranslateGemma, HY-MT), per cue | used in place of Gemma 4 where it scores better | optional | waits on local-ai's comparison (§26.1, item 9) |
| S57 | `mlx-whisper`, Parakeet, or local Qwen3-ASR on CUDA, in-process | each usable as an engine | optional | not in v1 (§1) |
| S58 | an MKV with embedded subtitle tracks | a track imported as with an SRT | optional | not in v1 (§15.4) |
| S59 | YouTube's player in the editor | plays a YouTube video without keeping it | optional | needs a CSP exception (§6.3); **keep video** instead |
| S60 | speaker labels | cues name who speaks | optional | not in v1 |
| S61 | the version history of a track | earlier versions listed and restorable | optional | the data is kept from Phase 2's Save on (§20) |
| S62 | a sidecar after many saves | compacted without losing a head or a projection | optional | about 50 KB per saved version (§14.7) |
| S64 | Save meets a subtitle file vid2sub didn't write | the UI asks, file by file, whether to replace it (§6.6) | optional | Save names the file and the `--overwrite-foreign` command meanwhile ([Q&A item 22](2026-10-14-vid2sub-qa.md)) |
| S65 | a video renamed outside vid2sub, its sidecar under the old name | the sidecar re-linked by identity (§8.3) | optional | nothing is lost: renaming the video back finds it ([Q&A item 23](2026-10-14-vid2sub-qa.md)) |
| S67 | a show with its subtitles burned into the picture | the burned-in text read by OCR (frames, the subtitle band cropped, Chinese OCR, timing from text changes) as a source track, beside or instead of speech recognition | optional | a new engine; waits for §13.4's split and §8.6's threshold to show how much is still missing ([Q&A item 38](2026-10-14-vid2sub-qa.md)) |

## Open items and risks

- **M1's pending checks** (§29): the Plex and Jellyfin codes, whisper.cpp's cue timing without DTW
  against a hand-corrected episode, Qwen3-ASR's speed on an idle Mac, a real YouTube download
  (deno isn't installed on Dan's Mac yet), and whether ffmpeg 6.0 is the right floor. All run in
  Phase 2's first task.
- **Japanese reading speed:** at 4 characters per second Gemma condenses heavily (§29); revisit
  against real episodes in that task.
- **Japanese routing:** `whisper-large-v3` comes first for Japanese (§11.2), and since local-ai's
  44l (2026-11-12) it is on the Spark, in the starter as `spark-large-v3`, so Spark-first routing
  sends Japanese there. A comparison with turbo and Qwen3-ASR on real episodes settles the order.
- **Qwen3-ASR on the Spark** (Dan, 2026-10-23;
  [Q&A items 59 and 68–72](2026-10-14-vid2sub-qa.md)): local-ai's speech service runs it with its
  forced aligner, by hand, while `make speech` runs; vid2sub reads it with the OpenAI parser and
  uses it only for a run that names it, from the Mac (Phase 2, Task 20, S22). Whether its long
  episodes are usable, and so whether it goes first by itself (`auto = true`, §5.1), is Dan's
  call after his own runs: on the one TV drama local-ai tried, 12 of 32 chunks looped. On the
  Spark itself vid2sub reaches it once local-ai puts it behind the front (its Stage 2).
- **Playback in Phase 2's editor** (decided 2026-10-23, [Q&A item 13](2026-10-14-vid2sub-qa.md)):
  the playback audio and the cache come into Phase 2, so an episode whose audio the browser can't
  play (AC-3, E-AC-3, DTS, TrueHD) still has sound; the preview copy stays in Phase 3.
- **The CSP Shiny and shinyreact need** (§29, M2): if it needs more than the spec allows, that is
  a spec change, for Dan.
- **local-ai's Phase 3** (§17.4): role aliases and `x-spark-model`. Refusals already arrive from
  local-ai's front (its Phase 2a, #41 and #42) and are waited out (§17.4).
- **vid2sub's own Spark key, and a record of what it used** (Dan, 2026-11-12,
  [Q&A item 58](2026-10-14-vid2sub-qa.md)): local-ai gives vid2sub its own key, so the Spark's
  meter shows its spend apart; vid2sub records the answering model and each reply's token counts
  in the sidecar and `run --json`, and prints a dollar estimate per run priced from local-ai's
  price files; a proxy price for transcription is local-ai's to set. It waits on local-ai's
  answer on its #52, and gets a plan task then.
- **whisper.cpp reports no compression ratio** (2026-11-10, found in the runs behind
  [Q&A item 55](2026-10-14-vid2sub-qa.md)): §8.7's guard and §12's `halluc` check on it never fire
  for whisper.cpp, so a looping chunk's text goes on as the next prompt. Harmless on the Spark
  under `max_context = 0`; live for a local whisper.cpp server or an entry that sends
  `max_context` above 0. vid2sub could compute the ratio itself.
- **local-ai's 44l deploy** (2026-11-12, its `phase-2a`, §26.1's note): Qwen3.6 became the
  always-loaded model and Gemma went on demand, so §11's Gemma rows, the README and the catalog
  now say so (Q&A item 56); Whisper large-v3 arrived on demand and is in the starter (the
  Japanese routing item above); and the Spark's Qwen3-ASR is a by-hand service that looped on TV
  drama (the Qwen3-ASR item above).
- **Open for Dan since 2026-10-14** (§28): no embedded YouTube player in v1; Intel Macs
  unsupported.

## Revisions

- 2026-10-23: plan-driven-development adopted: large, public, the Pages editor as the live demo
  with the docs read on GitHub, on GitHub as now, attended
  ([Q&A items 1–5](2026-10-14-vid2sub-qa.md)) (`a05066a`).
- 2026-10-23: M1 is Phase 1 and M2–M4 are Phases 2–4; M1's exit test opens Phase 2; the spec
  gains these parts in place; all three plans are written in full before approval
  ([Q&A items 6–9](2026-10-14-vid2sub-qa.md)) (`a05066a`).
- 2026-10-23: the playback audio and the cache move from M3 to Phase 2; the preview copy stays in
  Phase 3 ([Q&A item 13](2026-10-14-vid2sub-qa.md)) (`12ebdce`).
- 2026-10-25: the kickoff council's findings answered: one lock per sidecar, new cues with ids
  the page proposes, a paused queue that resumes itself, one set of checks for every typed path,
  Save naming someone else's file, the first-chunk language check (re-linking to Later),
  `vid2sub write --merge`, the PyPI name claimed, and a release dispatching `pages.yml`
  ([Q&A items 18–26](2026-10-14-vid2sub-qa.md)) (`6ce7434`).
- 2026-10-25: the spec and the Phase 2, 3 and 4 plans approved, with the plans' eleven flagged
  spec changes ([Q&A item 27](2026-10-14-vid2sub-qa.md)).
- 2026-11-03: §14.5 says a Save's parent is the head its edits started from, not the current head
  (a clarification S32 needs: a head that moved meanwhile leaves a conflict, not a silent
  replacement) (Phase 2, Task 6).
- 2026-11-04: §13.4 says an imported line (no `src`) is never stale and Retranslate stale never
  replaces it ([Q&A item 45](2026-10-14-vid2sub-qa.md)) (Phase 2, Task 7).
- 2026-11-10: §9.3 sends a transcription model's `request_extra` with each chunk, and §5.1's
  `spark-turbo` sets `max_context = 0`, since whisper.cpp otherwise loops on long chunks of TV
  drama; the cost, accepted, is that the Spark's whisper.cpp ignores the prompt, so a glossary
  helps only translation there (§8.7, §16) ([Q&A item 55](2026-10-14-vid2sub-qa.md)); §26.1 gains
  local-ai's status.
- 2026-11-13: §11.2 routes the Spark's models first, in three groups (endpoint models that aren't
  cloud, then in-process, then cloud), and §10 detects the language the same way (Dan, Q&A items
  57, 59 and 61); an unreachable Spark is waited for, then the run stops (Q&A item 60); Gemma
  loads on demand on the Spark (Q&A item 56); §17.4 names the refusals waited out and how long
  (local-ai #41, #42); §5.1's starter gains `spark-large-v3`; an open item records Q&A item 58
  (`53a54b8`, `f38dc3c`, `ecac6b5`, `5f2f0e6`).
- 2026-11-30: vid2sub takes plan-driven-development 71a6b6b: the git hooks, the leak check with
  Dan's private denylist, and `docs/agents/`, so the open item on the workflow's own gaps closes
  and `phase-2` has a standing push OK; §23.1's leak scans add the leak check, which CI runs over
  commits from a baseline on; §23.2 gains `shellcheck`; vid2sub's one gitleaks allow moves into
  `.githooks/gitleaks.toml` ([Q&A items 62–67](2026-10-14-vid2sub-qa.md)).
- 2026-12-06: the Spark's Qwen3-ASR comes through local-ai's speech service, read by the OpenAI
  parser and named `qwen3-asr` whatever its parser (§9.1–§9.3); routing and detection choose it
  only for a run that names it until Dan's config says `auto = true` (§5.1, §10, §11.2); vid2sub
  reaches it from the Mac only until local-ai's Stage 2; its live test has its own opt-in,
  `VID2SUB_LIVE_SPEECH=1` (§22.8); and S22 closes `built` on a recorded answer and that test,
  with Dan deciding when its long episodes are usable
  ([Q&A items 68–72](2026-10-14-vid2sub-qa.md)) (Phase 2, Task 20).

## Contents

Above: the Outline, the Scenarios (with Later), Open items and risks, and Revisions.

1. Purpose and scope
2. Users, languages and platforms
3. Architecture
4. Repository layout and packaging
5. Configuration
6. Security model
7. Privacy
8. Media pipeline
9. Transcription engines
10. Detect, suggest, confirm
11. Model catalog
12. Building cues
13. Translation
14. The sidecar and data model
15. Subtitle files
16. Glossary
17. Jobs and the queue
18. CLI
19. The local web app
20. The editor
21. The Pages editor
22. Testing
23. CI, releases and distribution
24. Development conventions
25. Milestones
26. Items for other repos
27. Council review, 2026-10-14
28. Decision log
29. Verify during the build

***

## 1. Purpose and scope

**Goal (Dan, 2026-10-14).** Better closed captions, or a good starting point for them, for
YouTube videos and TV shows. Point the app at a video; the user's machine downloads it if
needed, extracts the audio, transcribes it into subtitles in the video's language
(auto-detected, overridable), optionally translates them, and writes SRT or ASS.

**Principles.**
- **The user's machine does the work.** There is no vid2sub server. vid2sub is a Python CLI
  application with a local web app over the same core (§3.1). Both run commands on the user's own
  computer, against models on that computer, on a machine they run (a DGX Spark reached through
  an SSH tunnel), or, only when they opt in for a run, a cloud API.
- **The app stores no state of its own.** Settings live in a file the user writes (§5); keys
  live in the user's environment; results live next to the video (§14, §15). Caches are
  disposable (§8.9).
- **Never overwrite an artifact.** The sidecar is append-only; subtitle files are projections of
  it and are only ever rewritten when vid2sub wrote them (§14, §15). This is the rule Dan's
  `audio-router` and `recordings` follow.
- **Cross-platform.** macOS, Windows and Linux, each with README setup that covers the
  modelling parts (§2.3, §23.5).

**In scope for v1.** Everything in §3–§24, delivered in the order of §25.

**Not in v1** (the Later list in §25 says when each might come): the Pages UI driving a local
engine ("B", §3.3); importing subtitle tracks embedded in MKV files; embedding YouTube's player;
speaker labels; a `vid2sub compare` model comparison; dedicated translation models
(TranslateGemma, HY-MT); `mlx-whisper`, Parakeet and local Qwen3-ASR on CUDA as in-process
engines; a version-history UI; sidecar compaction.

## 2. Users, languages and platforms

### 2.1 Users

Dan first, on a Mac with the DGX Spark at home. The app and README are written so another person
can install it on their own machine with their own models or an OpenAI key.

### 2.2 Languages (Dan, 2026-10-14)

- **Input:** Mandarin, Cantonese, Japanese, English.
- **Output:** mainly English. English in → English captions out is a real case too.
- **Not one model for everything.** Each source language gets the model that is best at it
  (§11), suggested after the audio is sampled and the user can override (§10).

### 2.3 Platforms

| Platform | Supported | Local transcription engine in v1 |
|---|---|---|
| macOS 14+ on Apple Silicon | yes | `mlx-qwen3-asr` in-process (§9.4) |
| Windows 10/11 x64 | yes | `faster-whisper` (CPU, or NVIDIA through the CUDA 12 cuBLAS runtime) |
| Linux x64 / aarch64 | yes | `faster-whisper` (CPU or NVIDIA) |
| Intel Macs | no | onnxruntime, needed by the VAD (§8.6), has no Intel macOS wheel |

Any platform can use an OpenAI-compatible endpoint instead (§9.3): the Spark, OpenAI, a local
whisper.cpp server, or `mlx-qwen3-asr serve`.

Python ≥3.12. The floor comes from the engines' wheels, not from Pyodide (`recordings` needs 3.14
and still ships Pyodide's 3.12); the pure core is tested on 3.12 and 3.14 (§22).

## 3. Architecture

### 3.1 Three ways to run it

The diagram: [Three ways to run it](../../architecture.md#three-ways-to-run-it), in
`docs/architecture.md`.

- **The CLI** (`vid2sub run`, `detect`, `translate`, …; §18): a Python command-line application
  for the terminal and for batch work, such as a season, a folder tree, a list of files, a script
  or a scheduled job. It needs no browser and no Node. It is installed as a uv tool, or editable
  from a clone (§23.5). Dan, 2026-10-14: vid2sub is a CLI application, not only a web app.
- **The local web app** (`vid2sub serve`): the same core behind a Python engine on `127.0.0.1`
  that serves the React UI, runs jobs, and reads and writes files next to videos.
- **The Pages editor** (`chendaniely.github.io/vid2sub/`): the same UI and the same pure Python
  subtitle code running in the browser through Shinylive. It opens a folder on the user's disk,
  plays the video, edits and saves subtitles. It cannot generate subtitles (§21).

Generating subtitles happens only in the core, through the CLI or `vid2sub serve`; the two share
every behaviour (§18.3).

### 3.2 Core library with a CLI and the app on top (Dan, 2026-10-14)

All behaviour lives in `vid2sub`'s core: plain functions and small classes for probing,
extracting, chunking, transcribing, building cues, translating and writing. The CLI (§18) and the
web app (§19) call the same core. The subtitle model (`vid2sub.subs`) and the catalog
(`vid2sub.catalog`) are **pure**: standard library, pydantic, pysubs2, opencc-purepy and
charset-normalizer only, no I/O beyond what callers hand them, so they run unchanged in Pyodide.
An import-graph test enforces it (§22).

### 3.3 "B", later: the Pages UI driving the local engine

Dan wants B if it can be made to work (2026-10-14). It is not in v1, but v1 is shaped for it:
- The Shiny server talks to a **Backend** interface whose requests and responses are versioned,
  JSON-serialisable types keyed by item id. `LocalBackend` (the engine) and `BrowserBackend`
  (Pages) implement it. B adds a small versioned JSON API over `LocalBackend`; it never exposes
  the Shiny websocket cross-origin (§6.10).
- B's own security rules are decided now (§6.10).

## 4. Repository layout and packaging

### 4.1 Layout

```
pyproject.toml            one distributable package: vid2sub
src/vid2sub/
  subs/                   PURE — model.py (Word, Cue, Track…), build.py (cues from words, §12),
                          edit.py (split/merge/nudge/insert/delete), lint.py, text.py (EAW width,
                          kinsoku, canonical text), formats.py (SRT/ASS via pysubs2, §15),
                          sidecar.py (records, heads, merge, §14), naming.py (§15.1),
                          scripts.py (OpenCC Traditional/Simplified), translate_shape.py
                          (batch schemas + partition validator, §13)
  catalog.py              PURE — the model catalog (§11)
  parse/                  PURE — engine response parsers → normalised words (§9.2)
  media/                  probe.py, identity.py, decode.py, vad.py (Silero v6 ONNX), chunk.py,
                          preview.py, youtube.py, tools.py (resolving and running ffmpeg/yt-dlp)
  engines/                base.py (Engine protocol), endpoint.py, qwen_mlx.py,
                          faster_whisper.py, clients.py (the one client factory, §7.2)
  translate/              chatlas provider factory, batching, staleness
  pipeline.py             one job = ordered stages, progress events, cancellation
  jobs.py                 the in-memory queue (§17)
  config.py               vid2sub.toml loading and validation (§5)
  security.py             launch token, safe paths and writes, subprocess env (§6)
  cli.py                  `vid2sub …` (§18)
  web/
    app.py                FastAPI shell: /auth, /healthz, /media/{token}; Shiny mounted at /
    guards.py             HostGuard, WriteGuard (copied from recordings), TokenGuard, CSP
    server.py             the shinyreact server (ReactApp(server) is called in this file)
    backend.py            Backend protocol, LocalBackend, BrowserBackend
    www/                  ui.js + ui.css (build output), fonts
frontend/                 Vite + React 19 + TypeScript + Tailwind v4 + shadcn (radix-nova)
pages/                    the Shinylive entry (app.py, requirements.txt)
demo/                     a public-domain clip, its canned sidecar and subtitles, CREDITS.md
scripts/                  build_pages.py, brand_css.py, shinylive_local.py, rangeserver.py,
                          build_index.py (copied from recordings where noted, §4.4)
tests/  _brand.yml  Makefile  CLAUDE.md  README.md  vid2sub.example.toml
```

### 4.2 Dependencies

- **Core:** pydantic (≥2.10, the Pyodide floor is 2.10.5), pysubs2 (≥1.9), opencc-purepy
  (≥1.4, behind `subs/scripts.py` so it can be swapped), charset-normalizer, fastapi, uvicorn,
  shiny and shinyreact (pinned exactly, matching `recordings`), chatlas (≥0.23), openai,
  httpx, numpy, onnxruntime, `yt-dlp[default]` (lower bound only; a stale yt-dlp breaks on
  YouTube), platformdirs.
- **Extras:**
  - `[mac]`: `mlx-qwen3-asr[aligner]` (≥0.4.4; macOS 14+ on Apple Silicon).
  - `[whisper]`: `faster-whisper` (all platforms, CPU).
  - `[nvidia]`: `faster-whisper` plus the CUDA 12 cuBLAS runtime wheels (Windows and Linux).
- **Not an extra:** `qwen-asr`. It hard-pins transformers and accelerate, pulls in gradio and
  flask, is unsatisfiable together with `mlx-audio>=0.5`, and PyPI's torch is CPU-only on Windows
  (council, 2026-10-14). Qwen3-ASR runs on the Mac through `mlx-qwen3-asr` and on the Spark
  through a service local-ai builds (§26.1, item 7).
- `[tool.uv] conflicts` declares any extras that can't resolve together.
- **System tools,** checked by `vid2sub doctor` (§18): ffmpeg and ffprobe (≥6.0), deno (≥2.3;
  yt-dlp's only default JavaScript runtime for YouTube).

### 4.3 Versions and pins

Exact pins for shiny, shinyreact, shinylive and the npm `@posit-dev/shinyreact` types package,
upgraded together by the procedure in `recordings`' CLAUDE.md (§24). Lower bounds for engines
and yt-dlp. `uv.lock` committed; CI runs with `UV_FROZEN=1`.

### 4.4 Code copied from Dan's other repos

Copied files carry a header naming the source repo, path and commit, and are relicensed under
this repo's licence where Dan owns both. Planned copies:
- `recordings`: `hosts.py` (HostGuard, WriteGuard), the media route, `scripts/build_pages.py`,
  `brand_css.py`, `shinylive_local.py`, `rangeserver.py`, `_brand.yml`, the frontend's
  `Player.tsx`, `TranscriptTab.tsx` patterns, `lib/transcript.ts`, `lib/theme.ts`, `ThemeSwitch`,
  `sr.ts`, `vite.config.js`, and `media.py`'s decode (which already carries audio-router's
  provenance, so decode has one lineage).
- `audio-router`: `vocabulary_prompt` and `prompt_sha` (`stages/transcribe.py`), the
  version-string recipe (`worker.py`).
- `meanwhile`: `FolderPicker` and `media/folder.ts`, changed to `mode: 'readwrite'` (§21).
- `faster-whisper` (MIT, third party): `silero_vad_v6.onnx` and the torch-free
  `get_speech_timestamps`, with its licence (§8.6).

`vid2sub` does not import `recordings` or `audio-router`: `recordings` core needs Python 3.14 and
pins pydantic; `audio-router`'s engine set is closed. They share a data contract instead (§14.4).

## 5. Configuration

### 5.1 `vid2sub.toml` (Dan, 2026-10-14)

Settings live in one TOML file the user writes. **The app never writes it**, and **it refuses
key values**: only the *names* of environment variables that hold keys. Found at `--config PATH`,
else `VID2SUB_CONFIG`, else the platform config directory (`~/.config/vid2sub/vid2sub.toml` on
macOS and Linux, `%APPDATA%\vid2sub\vid2sub.toml` on Windows). `vid2sub config init` prints a
starter file to stdout. `vid2sub.example.toml` in the repo is the template (named `.toml`, not
`.env`, and never holding a secret).

```toml
[server]
port = 8765
open_browser = true

[privacy]
local_hosts = ["127.0.0.1", "localhost", "::1"]   # where a `local = true` model may live

[endpoints.spark]
base_url = "http://127.0.0.1:9100/v1"     # make tunnel (local-ai)
key_env = "SPARK_API_KEY"                 # VID2SUB_SPARK_API_KEY once local-ai Phase 3 issues one

[endpoints.openai]
base_url = "https://api.openai.com/v1"
key_env = "OPENAI_API_KEY"
allow_typed_key = true                    # a key may be typed into the UI for this endpoint (§5.3)

[models.spark-turbo]
catalog = "whisper-large-v3-turbo"        # catalog entry: descriptions, languages (§11)
endpoint = "spark"
model = "whisper-large-v3-turbo"          # the name the server knows
parser = "whisper.cpp"                    # response shape (§9.2)
local = true                              # valid only because spark's host is in local_hosts
request_extra = { max_context = 0 }       # form fields sent with each chunk (§9.3)

[models.spark-large-v3]                   # loads on demand on the Spark (Q&A items 57, 59)
catalog = "whisper-large-v3"
endpoint = "spark"
model = "whisper-large-v3"
parser = "whisper.cpp"
local = true
request_extra = { max_context = 0 }

[models.spark-gemma]
catalog = "gemma-4-26b-a4b"
endpoint = "spark"
model = "gemma-4-26b-a4b"
task = "translate"
local = true
concurrency = 1
request_extra = { chat_template_kwargs = { enable_thinking = false } }

[models.mac-qwen]
catalog = "qwen3-asr-1.7b"
engine = "mlx-qwen3-asr"                  # in-process; local by definition

[models.openai-whisper]
catalog = "openai-whisper-1"
endpoint = "openai"
model = "whisper-1"
parser = "openai"

[defaults]
targets = ["en"]
formats = ["srt"]
youtube_dir = "~/Movies/vid2sub"
cache_max_gb = 20
# vad_threshold = 0.25  # lower finds more speech under music, and more noise (§8.6)
```

A model entry may also set `auto`: whether routing (§11.2) and detection (§10) may choose the
model for a run that doesn't name it with `--model`. Left out, it is true for every model but
Qwen3-ASR on an endpoint, which is local-ai's speech service: up only while Dan runs
`make speech` by hand, so a configured entry would otherwise hold up every run while it is down
([Q&A item 68](2026-10-14-vid2sub-qa.md)). Dan sets `auto = true` on it once he calls its long
episodes usable (item 72). That entry isn't in the starter: the README gives it, as local-ai's
how-to does.

### 5.2 Validation

- Unknown keys anywhere are refused at load, naming the key and the line (an `audio-router`
  lesson).
- A key-looking value (`sk-…`, or any `*_key`/`*_token` field holding a value rather than an env
  var name) is refused, naming only the field.
- `local = true` is refused unless the model is in-process or its endpoint's host is in
  `privacy.local_hosts`.
- A key is sent over plain `http` only to a loopback address or a Tailscale address (in RFC
  6598's shared address space, or a `*.ts.net` name); otherwise the endpoint must be `https`.
- Every config key has a test proving its value reaches the code that uses it (an
  `audio-router` lesson).

### 5.3 Keys

- **From the environment, by name, at call time.** On Dan's Mac `~/.secrets` exports them through
  `.zshrc`; on Windows, `setx` or a PowerShell profile. A long-running engine keeps the
  environment it started with, so the 401 hint says to restart vid2sub from a shell that exports
  the key.
- **Typed into the UI (Dan, 2026-10-14):** allowed only for an endpoint declared with
  `allow_typed_key = true`. The key is held in the engine's memory for that run, scoped to that
  endpoint's origin, never written, logged or sent back to the UI (which shows only "key entered
  for this session"), and dropped on exit.
- **A key goes only to the origin its endpoint declared** (§6.4).

### 5.4 Precedence

CLI flags (per run) > `vid2sub.toml` > built-in defaults. UI changes are per session and never
written; **Settings → Copy settings** gives the current session's settings as TOML to paste into
the file, never including a key. A model entry's `task` defaults to `transcribe`.

## 6. Security model

The engine is a local RPC server that lists directories, reads and writes files, runs
subprocesses and sends requests carrying API keys, and it runs on other people's machines. The
council's red team (§27) found three blockers in the first draft; the rules below fix them.

### 6.1 Binding and the launch token

- The engine binds `127.0.0.1` only.
- **Per-launch token, as Jupyter does.** On start the engine makes `secrets.token_urlsafe(32)`.
  It opens the browser through a redirect file (mode 0600, in a private temp directory) that
  sends the browser to `http://127.0.0.1:<port>/auth#t=<token>`; the token is in the fragment,
  so it never reaches the server's logs or the command line (`ps`). The `/auth` page's script
  (served as a file, no inline script) posts the token to `/auth` and receives an `HttpOnly`,
  `SameSite=Strict` cookie whose name includes the port (`vid2sub-8765`), then replaces the URL.
  The CLI also prints that URL for opening by hand, only to a terminal; any other output gets the redirect file's path instead (Phase 2 Decision 12).
  Cookies ignore ports, so a server the browser visits on another port of 127.0.0.1 receives the
  cookie and could replay it; the token's protection assumes no hostile local server (Phase 2
  Decision 34).
- **Every route and the websocket handshake require the cookie**, except `/auth` and its script,
  and `/healthz`, which returns only `{"ok": true}`.

### 6.2 Origin and write guards

Copied from `recordings` (`hosts.py`), and kept because other localhost ports count as same-site:
- **HostGuard:** HTTP requests with a Host outside the allowlist get 400. A websocket is closed
  (1008) before accept unless the Host is allowed, the Origin is exactly `http://<Host>` with the
  port, and `Sec-Fetch-Site` is empty, `same-origin` or `none`.
- **WriteGuard:** every response gets `Cross-Origin-Resource-Policy: same-origin`,
  `Cross-Origin-Opener-Policy: same-origin`, `X-Frame-Options: DENY`,
  `Referrer-Policy: same-origin`. Any method other than GET/HEAD/OPTIONS needs a same-origin
  request with `Content-Type: application/json`.
  A request with no `Origin` passes as "not a browser", which Decision 34 already accepted.
- **No GET request writes anything or starts a process.** Shiny bookmarking stays off.

### 6.3 Content-Security-Policy and untrusted text

Any script on the app's origin controls everything, so nothing hostile may run there.
- **CSP on every page:** `default-src 'self'; script-src 'self'; connect-src 'self';
  object-src 'none'; base-uri 'none'; frame-ancestors 'none'; img-src 'self' data: blob:;
  media-src 'self' blob:`. Style rules are whatever Shiny and shinyreact need, verified in M2
  (§29); never `unsafe-eval`.
- **Untrusted text is rendered as plain text** in React: subtitle text (SRT `<font>` tags, ASS
  `{\…}` overrides), MKV tags, YouTube titles, file names, LLM output, error bodies, `/v1/models`
  lists. The caption overlay renders `<i>` only, through a whitelist; never
  `dangerouslySetInnerHTML`.
- **Fonts are served locally.** The app makes no third-party requests.
- `/media/` responses send `Content-Security-Policy: sandbox`, `X-Content-Type-Options: nosniff`
  and `Cache-Control: no-store`.
- Hostile sample files (§22.4) are part of the test suite.

### 6.4 Endpoints and keys

- **Endpoints, key env var names, `local` flags, the YouTube output folder and the list of
  models are fixed at launch** by `vid2sub.toml`. The UI only chooses among them. A URL can't be
  typed into the UI.
- **A key goes only to the origin it was declared with.** Every client gets `api_key` and
  `base_url` passed explicitly (never read from `OPENAI_API_KEY`/`OPENAI_BASE_URL` by the SDK),
  with redirects refused (`follow_redirects=False`), so a 307 can't re-send audio or a key
  elsewhere. A plain-http endpoint is reached directly, never through a proxy named by the
  environment; an https one may use a proxy, which sees only `CONNECT` (Phase 2 Task 12).
- **One client factory** (`engines/clients.py`) creates every openai, httpx and chatlas client.
  A test fails if any other module constructs one (§22.4).

### 6.5 Paths

- **Reads:** only files the user added this launch (typed, browsed to, or in a folder they added)
  and files vid2sub derives from them (sidecar, glossary, subtitles next to the video).
- **Writes:** only (a) the sidecar, subtitle projections and the glossary next to an added video,
  (b) the YouTube output folder from `vid2sub.toml`, (c) the cache (§8.9), (d) per-job scratch.
- **The in-app file browser** lists home and mounted volumes (`/Volumes`, drive letters,
  `/media`, `/mnt`), shows only folders, video and subtitle files, and hides dotfiles and
  credential folders (`.ssh`, `.aws`, `.gnupg`, `.config/gh`, …).
- **Accepted paths are fully qualified.** UNC paths only when the user typed or browsed to them,
  never when read from a file's contents (a UNC path leaks the NTLM hash).
- **`safe_component()`** builds every file name vid2sub writes: Unicode NFC, control and bidi
  characters stripped, `:` and other reserved characters replaced, Windows reserved names
  (`CON`, `NUL`, `COM1`… even with an extension) refused, trailing dots and spaces stripped,
  ≤255 bytes. YouTube titles go through it.
- **Media tokens:** `secrets.token_urlsafe(32)`, bound to the episode (its owner) and the engine's
  run, recording the file's device, inode, size and modification time so a swapped or rewritten
  file isn't served.

### 6.6 Writes

`safe_write()` is the only way vid2sub writes a file:
- write a temporary file in the target directory with `O_EXCL | O_NOFOLLOW` (on Windows, the
  equivalent create-new flags), fsync, then `os.replace`;
- refuse a target that exists and isn't a regular file (symlinks included);
- **never overwrite a file vid2sub didn't write** (one with no projection record in the sidecar,
  §15.3); the UI leaves it and names it, with the command that replaces it, and the CLI needs
  `--overwrite-foreign` (Dan, 2026-10-25: asking per file in the UI is on the Later table, S64);
- each Save carries the sidecar hash it started from (compare-and-swap, §14.6), so two tabs or a
  tab and a job can't overwrite each other;
- on Windows, a replace that fails with a sharing violation is retried with backoff, then fails
  with "Plex or antivirus has the file open".

### 6.7 Subprocesses

`media/tools.py` runs every child process (the one exception is the browser `vid2sub serve` opens: `serve` starts it through a `python -I` helper with the same allowlist, plus the desktop-session variables a browser opener needs (Phase 2 Task 11); the rule that children never inherit keys holds for it too):
- **absolute executable paths**, resolved by `doctor`'s rules (`shutil.which`, then known install
  locations such as `/opt/homebrew/bin`), never the current directory;
- **argument lists, no shell; `cwd` = the job's scratch directory**, created by `mkdtemp`
  (mode 0700);
- **a minimal environment** from an allowlist (`PATH`, `HOME`/`USERPROFILE`, `TMP`/`TEMP`,
  `LANG`, `SYSTEMROOT`, …), so children never inherit keys;
- **timeouts** proportional to duration.

**ffmpeg/ffprobe:** `-nostdin -protocol_whitelist file -format_whitelist <the demuxers vid2sub
accepts>`, inputs as `file:` + absolute path. A playlist disguised as `.mp4` can then neither
fetch URLs nor read other files.

**yt-dlp:** run from the engine's own environment with `--ignore-config --no-plugin-dirs
--use-extractors youtube --no-playlist -f bestaudio/best -P <scratch> -o "%(id)s.%(ext)s" --
<url>`. The URL's host must be `youtube.com`, `www.youtube.com`, `m.youtube.com`,
`music.youtube.com` or `youtu.be`, and the video id is validated (ids can start with `-`, hence
the `--`). Never `--exec`, `--cookies-from-browser`, `-U` or unsafe-extension options. The
downloaded file is renamed to `safe_component("<title> [<id>]").<ext>` in the YouTube output
folder.

### 6.8 Logs and errors

- vid2sub's own logger records job ids, stage names, durations and error kinds, **never titles,
  paths, tokens or keys** (the `audio-router` `TITLE_KEYS` rule). Titles reach only an
  interactive terminal, never `--json` output or logs.
- The `openai`, `httpx` and `chatlas` loggers are fixed at WARNING; chatlas runs with
  `echo="none"`; uvicorn's access log is off; `OPENAI_LOG` and `CHATLAS_LOG` are ignored.
- `redact()` removes every configured key value and typed key from any exception text before it
  is shown or logged.

### 6.9 The Pages origin

The Pages editor shares `chendaniely.github.io` with `recordings` and `meanwhile`, and Pages can't
send `frame-ancestors`. So the editor refuses to run inside a frame (checked in JS), never
persists folder handles, and touches no network beyond its own files.

### 6.10 Rules for B, decided now

- B gets its own origin (a custom subdomain), not `chendaniely.github.io`.
- Pairing is approved on the local machine (the engine shows a code; the user confirms in the
  terminal or the local UI).
- The bearer token travels in a header, never a cookie.
- CORS allows exactly B's origin, never `*` or `null`.
- The engine answers the Private Network Access preflight
  (`Access-Control-Allow-Private-Network`), and the docs expect Chrome's Local Network Access
  prompt. Safari is expected not to work.
- B uses the versioned JSON API over the Backend interface (§3.3), never the Shiny websocket.

## 7. Privacy

### 7.1 What leaves the machine

| Route | Sends | Never sends |
|---|---|---|
| Spark / any `local = true` model | audio chunks as `chunk-0003.flac` with metadata stripped; cue text and glossary for translation | file names, titles, paths |
| Cloud model (opt-in per run) | the same | the same |
| YouTube | the video id | anything else |

### 7.2 Cloud is opt-in, per run

- A model is local only if its entry says `local = true` and its endpoint's host is in
  `privacy.local_hosts`, or it runs in-process (§5.2). llama-swap or Ollama can pass a request to
  a hosted model on `localhost`, which is why the flag is per model, as in `recordings`.
- Everything else is cloud. A run may use a cloud model only when **that run** sets
  `allow_cloud`: the `--allow-cloud` flag, the checkbox on the Review screen, or the editor's
  Retranslate box, each starting unticked every time (Phase 2 Decision 33). **No config key or environment variable can preset it** (audio-router's
  rule: "no config key can make the exception a default").
- `clients.make_client(model, run)` raises `CloudNotAllowed` otherwise. It is the only factory
  (§6.4), so the check can't be skipped.
- Never fall back to another model or to the cloud when a model fails (§17.4).

### 7.3 Uploads

- Chunks are uploaded as `("chunk-0003.flac", bytes, "audio/flac")`, never as a path object (the
  SDK would send the real file name).
- Chunks are encoded with `-map_metadata -1 -fflags +bitexact`. ffmpeg otherwise copies an MKV's
  title into the FLAC, and the Spark's whisper-server (with `--convert`) logs ffmpeg's report,
  metadata tags included. A test checks the tags are empty (§22).

## 8. Media pipeline

### 8.1 Resolve

A local path (must exist and be a regular file), or a YouTube URL downloaded by yt-dlp (§6.7) into
the job's scratch directory and then moved, under a safe name, into the YouTube output folder:
audio only by default; the whole video when **keep video** is ticked (Dan, 2026-10-14). The
output folder is `defaults.youtube_dir`, or the platform's Videos folder + `vid2sub` when unset. A bot-check failure says to upgrade yt-dlp (`uv tool upgrade vid2sub
--upgrade-package yt-dlp`).

### 8.2 Probe

`ffprobe -show_format -show_streams -of json`: duration, `format.start_time`, video codec, every
audio stream (index, codec, channels, language tag, `disposition.default`, `start_time`).

**Browser playability** comes from the probe plus the browser's own `canPlayType`, reported by
the UI. Audio in AC-3, E-AC-3, DTS or TrueHD counts as unplayable even when the video codec plays
(silent playback is worse than none). So does a file whose chosen audio track (§8.4) isn't its
first, because a page can't choose the track a `<video>` plays: the editor then plays that track's
playback audio with no picture (Dan, 2026-11-09).

### 8.3 Video identity

Hashing a multi-GB file over SMB on every open is impractical. A video is identified by
`{size, quick_sha256, duration_ms}`, where `quick_sha256` hashes the size, the first MiB and the
last MiB. The full SHA-256 is computed by streaming during a job and appended to the sidecar as an
identity record (§14.2). On a mismatch the app warns with the difference rather than discarding
anything; re-linking an orphaned sidecar after a rename, by identity, waits (S65; Dan,
2026-10-25). Two videos with the same
stem in one folder are refused, because their sidecars and subtitles would collide.

### 8.4 Pick the audio track

The track whose language tag matches the chosen source language, else the file's default track,
else the first. The Review screen lists every track (language, codec, channels) for override
(Dan, 2026-10-14).

### 8.5 Decode and the timeline offset

Decode the chosen track to 16 kHz mono PCM WAV in scratch (`recordings`' `media.py` decode, §4.4).
Cue times are on the **player's timeline** (0 = start of playback). If the audio stream starts
later than the earliest stream (an MKV audio delay, an MPEG-TS `start_time`), the difference is
recorded as `timeline_offset_ms` and added to every word time. Tests use clips generated with an
audio delay (§22).

### 8.6 Voice-activity detection

Silero VAD v6 (ONNX) on onnxruntime with numpy, using the model file and the torch-free
`get_speech_timestamps` vendored from `faster-whisper` (MIT). ffmpeg's `silencedetect` is
energy-only and fails under music; the `silero-vad` PyPI package needs torch (council). Speech
regions are kept in the transcript's `meta` so the cue builder can drop words that fall in
non-speech (§12.5). The speech threshold is 0.25, lower than Silero's 0.5, to catch dialogue
under music. It was measured on M1's exit-test episode, a 45.6-minute Mandarin drama (Phase 2
Task 27). 0.5 found 16.5 minutes of speech and 0.25 found 19.7. Of the spans 0.25 added, 4 of
72 transcribed as invented lines; the rest were dialogue, fragments too short to make out alone,
and the closing song. Transcribed end to end, 0.25 brought back 92 dialogue cues that 0.5 had
missed. It is settable as `[defaults] vad_threshold` in `vid2sub.toml` and per run with
`--vad-threshold` (Dan, 2026-11-02). The transcript's `meta` and its version (§9.6) record the
threshold used, and finished chunks are cached per threshold (§8.9).

### 8.7 Chunking

- Each engine declares `max_chunk_s` (§9.1); for the endpoint engine it comes from the model's
  catalog entry, since one endpoint engine serves several model families. 300 s for
  Whisper-family models, 180 s for Qwen3-ASR (its aligner re-chunks above 180 s), whether
  in-process or behind `mlx-qwen3-asr serve`.
- Speech regions are grouped into chunks whose **core** is at most `max_chunk_s − 2 × pad`
  (pad 0.5 s), cut at the midpoint of a silence.
- Inside a chunk, non-speech spans longer than 2 s are replaced with silence, which cuts Whisper's
  invented lines over music.
- A chunk's offset is the time of the first sample sent, padding included. A word belongs to the
  chunk whose core contains its midpoint.
- **The language is fixed per job** (chosen at Review, §10) and passed with every chunk. Each
  chunk's detected language is recorded in `meta` only.
- **Prompt per chunk:** the glossary's terms (§16), then the previous chunk's last ~200
  characters, unless that chunk was flagged as hallucinated. Whisper prompts are truncated to fit
  its 224-token prompt window, glossary first. The Spark's whisper.cpp ignores it under
  `max_context = 0` (§9.3). *(2026-11-10: "flagged" here is a compression ratio over 2.4, which
  whisper.cpp never reports, so a whisper.cpp chunk's text always goes on; Open items.)*

### 8.8 Preview copy

For an unplayable video, the editor plays a playback audio file (AAC stereo `.m4a`, made on
demand) straight away, and offers **Make preview copy**: H.264 480p with AAC stereo in MP4, using a
hardware encoder when available (VideoToolbox, NVENC, QSV), else `libx264 -preset veryfast`
(Dan, 2026-10-14).

### 8.9 Cache and scratch

- **Scratch:** a `mkdtemp` directory (0700) per job, holding the WAV and chunks, deleted when the
  job ends. Chunk results are kept in memory for the engine's lifetime so a resumed job doesn't
  redo finished chunks.
- **Cache:** the platform cache directory (`~/Library/Caches/vid2sub`,
  `%LOCALAPPDATA%\vid2sub\Cache`, `~/.cache/vid2sub`), keyed by video identity, holding playback
  audio and preview copies. Disposable, capped by `defaults.cache_max_gb` with least-recently-used
  eviction, cleared by `vid2sub cache clear`.

### 8.10 Keeping the machine awake

While the queue runs: `caffeinate -i -w <pid>` on macOS, `SetThreadExecutionState` on Windows,
`systemd-inhibit` on Linux when available.

## 9. Transcription engines

### 9.1 The Engine protocol

```python
class Engine(Protocol):
    name: str            # "whisper.cpp" | "openai" | "qwen3-asr" | "faster-whisper"
    max_chunk_s: float
    supports_prompt: bool
    def transcribe(self, chunk: bytes, *, language: str, prompt: str) -> RawResult: ...
    def detect_language(self, sample: bytes) -> dict[str, float]: ...   # ISO code → probability
    def stamp(self) -> ModelStamp: ...    # model + revision ("unknown" when not knowable)
```

Engine names follow `audio-router` and `recordings`: `whisper.cpp`, `openai`, `qwen3-asr`,
`faster-whisper` (later `mlx-whisper`, `parakeet`). The endpoint engine is named for its `parser`,
except that a Qwen3-ASR model is `qwen3-asr` whatever its parser: local-ai's speech service is
configured with `parser = "openai"` (§9.3), and Whisper's ambiguous `zh` (§10) isn't Qwen's
(Phase 2, Task 20). Heavy imports happen inside functions
(`audio-router`: mlx imports cost ~23 s), and in-process models are cached on the engine object
and released when the queue goes idle.

### 9.2 Normalised output and parsers

Every engine's response goes through a pure parser in `vid2sub.parse` into one shape:
- **Words follow Whisper's convention:** a leading space marks a word boundary, and
  `"".join(w.text for w in words) == segment.text`. CJK text has no spaces; Cantonese–English
  code-switching keeps the English words' leading spaces.
- **Times in integer milliseconds,** rounded once (chunk-offset sums otherwise produce values like
  `300.1000000000002`).
- **Untimed words** follow `recordings`' rule: start = end = the previous word's end, counted in
  `meta.untimed_words`. A segment whose words all lack times (Whisper's temperature fallback) is
  **unaligned** and keeps `words: []`.

Parsers, each with recorded fixtures (§22.3):
- `whisper.cpp` v1.9.4 `verbose_json`: `segments[].words` are BPE tokens, merged only to complete
  UTF-8 characters, so the parser merges them into words on the leading space. The top-level
  `language` is a full name ("japanese"); the ISO code comes from `language_probabilities`.
  `t_dtw` (when the server runs with DTW, §26.1) is in raw 10 ms units and is preferred over
  start/end when present. A token containing U+FFFD falls back to segment timing.
  Segments wrap at 60 characters unless `max_len` is set.
- OpenAI `whisper-1` `verbose_json` with `timestamp_granularities[]=word,segment`: words at the top
  level, assigned to segments by time. local-ai's speech service (§9.3) answers in this shape,
  with ISO language codes, one segment per chunk and words that are literal spans of the text,
  so this parser reads the Spark's Qwen3-ASR unchanged (Phase 2, Task 20).
- Qwen3-ASR in-process (§9.4): the forced aligner's units, onto which a pure
  `attach_punctuation(text, units)` maps the ASR text's punctuation (§29).
- `faster-whisper` segments with `word_timestamps=True`.

### 9.3 The endpoint engine

One engine for every OpenAI-shaped `/v1/audio/transcriptions` server: the Spark's whisper.cpp
(through llama-swap), local-ai's speech service (Qwen3-ASR 1.7B with its forced aligner, run by
hand on the Spark and reached from a Mac through `make tunnel`, with no key; `parser = "openai"`),
OpenAI, or a local whisper.cpp server. The `parser` field (§5.1) picks the response parser. Requests send `language`, `prompt`,
`response_format=verbose_json`, for OpenAI `timestamp_granularities[]`, and the model entry's
`request_extra` as further form fields. The Spark's whisper.cpp gets `max_context = 0` that way,
which stops a long chunk looping on its own earlier text and also makes it ignore the prompt, so a
glossary doesn't reach it ([Q&A item 55](2026-10-14-vid2sub-qa.md)). A `vid2sub.toml` made before
2026-11-10 gets it by adding `request_extra = { max_context = 0 }` under `[models.spark-turbo]`.
Responses' model headers are recorded (§9.6). local-ai's speech service takes vid2sub's ISO codes
as they are and ignores `prompt` and `timestamp_granularities[]`; vid2sub sends it chunks of at
most 180 s (§9.4), under its own 300 s, and the prompt still (a row on Phase 2's Phase-end list
weighs it).

### 9.4 `mlx-qwen3-asr` in-process (Mac)

Qwen3-ASR-1.7B with the Qwen3-ForcedAligner-0.6B on MLX, through `mlx-qwen3-asr` (≥0.4.4, native
MLX aligner, `--context` for vocabulary). `max_chunk_s = 180`. Qwen3-ASR **does** accept a
vocabulary context (council correction, 2026-10-14), so the glossary is passed as `context`.

### 9.5 `faster-whisper` in-process (Windows, Linux)

CTranslate2 conversions of Whisper large-v3 and large-v3-turbo, `word_timestamps=True`,
`vad_filter=False` (vid2sub's own VAD runs first). CUDA on Windows needs the cuBLAS 12 DLLs on
`PATH`; `doctor` checks and says how to fix it. CPU uses int8.

### 9.6 Version stamps

A transcript's `version` is `<model>@<rev12|unknown>+v<prompt_sha8>+p<pipeline8>`:
- `rev12`: the Hugging Face snapshot hash for in-process models (`audio-router`'s
  `model_revision`). For the Spark it is `unknown` today: llama-swap's `/v1/models` lists names
  only and whisper-server reports no model. When local-ai's Phase 3 sends `x-spark-model`, that
  header is recorded, and a header naming a different model from the one requested fails the job.
- `prompt_sha8`: `audio-router`'s `prompt_sha` of the glossary-derived prompt.
- `pipeline8`: a hash of the VAD model and settings, chunker version and prompt policy, so a
  pipeline change mints a new version.

## 10. Detect, suggest, confirm

Dan, 2026-10-14: the model picker comes after the audio is sampled and the language detected;
vid2sub suggests and the user overrides.

1. **Add.** Files or a folder (a season, sorted by `SxxEyy` when present) are probed in seconds.
2. **Sample.** For the first two files of each folder, in the background: decode, run VAD, take
   three ~20 s windows of speech at about 10%, 50% and 80% of the speech found (skipping theme
   songs and intros).
3. **Detect.** Each window is language-identified by the first usable detector in §11.2's three
   groups (the Spark's models, then in-process ones, then cloud with `--allow-cloud`; Dan, Q&A
   item 61), Qwen3-ASR before Whisper within a group, since Qwen3-ASR is the better detector
   (97.9% average accuracy in Qwen's benchmark, against Whisper large-v3's 94.1%). Whisper
   answers through the endpoint (`language_probabilities`). The votes give a confidence and flag
   mixed-language content. **Whisper often labels Cantonese as `zh`,** so when Whisper says `zh`
   the row asks "Mandarin or Cantonese?": with the Spark first, a Chinese file is asked about
   unless `--from zh` or `--from yue` says which. A model whose `auto` is false (§5.1), the
   Spark's Qwen3-ASR unless Dan's config says otherwise, detects only for a run that names it
   with `--model`; its `zh` is Mandarin, not Whisper's ambiguous one (the engine is named by its catalog family,
   §9.1; the controller's ruling in `d8b0cde`; Q&A item 68 for the rest).
4. **Suggest.** The catalog's routing (§11.2) picks a transcription model and a translation
   model. Models unavailable now are shown greyed with the reason ("Spark not reachable",
   "install `vid2sub[mac]`").
5. **Review.** One row per file; the rest of a folder inherits the sampled files' choices; the
   user overrides anything, with "apply to all".
6. **Start.** The queue runs unattended. Each job re-checks its first chunk's language and flags a
   disagreement in the editor rather than stopping.

## 11. Model catalog

### 11.1 Entries

`vid2sub.catalog` is data: one entry per model family with its languages, strengths, weak spots,
timestamp method, where it runs and how to install it. The UI's model pickers and Models page show
it; the README's model table is generated from it. `vid2sub.toml`'s `[models.*]` entries point at
catalog ids; catalog models with no configured entry are shown greyed with "add it to
vid2sub.toml".

| Catalog id | Good for | Weak spots | Runs on |
|---|---|---|---|
| `qwen3-asr-1.7b` (+ ForcedAligner-0.6B) | Mandarin, Cantonese (Qwen's numbers: WenetSpeech-Yue long 8.85 vs Whisper large-v3's 46.64; Cantonese dialogue 4.12 vs 31.04); strong English; Hong Kong and Guangdong accents; vocabulary context | Japanese supported, no published benchmark | Mac (`mlx-qwen3-asr`); the Spark from a Mac (local-ai's speech service, by hand; §26.1) |
| `qwen3-asr-0.6b` | the same, lighter | less accurate | Mac |
| `whisper-large-v3` | Japanese (until compared with Qwen3-ASR), 99 languages, vocabulary prompt (not on the Spark's whisper.cpp under `max_context = 0`, §9.3) | slower than turbo; poor on Cantonese | the Spark (loads on demand, since local-ai's 44l, 2026-11-12); Windows/Linux (`faster-whisper`) |
| `whisper-large-v3-turbo` | English → English captions, quick drafts | weaker on Cantonese and tonal languages; no translate task | the Spark (resident); Windows/Linux |
| `openai-whisper-1` | cloud fallback, any language | 25 MB per request (chunks fit); cloud opt-in | OpenAI |
| `gemma-4-26b-a4b` (translation) | Japanese → English, general; loads on demand on the Spark since local-ai's 44l (2026-11-12), so a run may wait for its load (Q&A item 56) | | the Spark |
| `qwen3.8-27b` (translation) | Mandarin/Cantonese → English | Dan's coder: on demand, one slot, 41 GiB; not a default | the Spark |
| `openai-gpt` (translation) | cloud fallback | cloud opt-in | OpenAI |
| *later:* `parakeet-tdt-0.6b-v3`, `kotoba-whisper-v2`, `translategemma`, `hy-mt-1.5` | | | |

Excluded with reasons recorded: Ollama for transcription (no speech-to-text), SenseVoice (no
native timestamps).

### 11.2 Routing

An ordered preference per source language; the first model available now wins. A route's
candidates go in three groups, each in route order: **(1)** endpoint models that aren't cloud (the
Spark, a local server), **(2)** in-process models (the Mac's Qwen3-ASR), **(3)** cloud models,
only with `--allow-cloud`. This is Dan's "Spark models first" of 2026-11-11, for all transcription
and translation (Q&A items 57 and 59): Mandarin with `spark-large-v3`, `spark-turbo` and the Mac's
Qwen3-ASR configured goes to large-v3, then turbo (warned weak), then the Mac; Cantonese goes to
the Spark's Whisper (warned weak) before the Mac's Qwen3-ASR. Language detection follows the same
groups (§10, Q&A item 61). The Mac's models are the fallback when the Spark answers without the
model, never when it doesn't answer: an unreachable Spark is waited for (`--wait-on-connection`),
then the run stops and a rerun carries on, as S08 and §17.4 say (Q&A item 60). The table gives each language's
order within the groups. The Spark's Qwen3-ASR, through local-ai's speech service (§9.3), is used
only for a run that names it (`--model`), since the service is up only while Dan runs it by
hand; once his config says `auto = true` (§5.1), which he sets when he calls its long episodes
usable, it goes first, as the table has it (Q&A items 68 and 72). Named and not answering, it
is waited for, then the run stops, as above.

| Source | Transcription | Translation to English |
|---|---|---|
| Cantonese | `qwen3-asr-1.7b` (Spark, then Mac) → `whisper-large-v3` (warns: weak); in the groups above, the Spark's Whisper comes before the Mac's Qwen3-ASR | `gemma-4-26b-a4b` → configured local endpoint → OpenAI (opt-in) |
| Mandarin | `qwen3-asr-1.7b` → `whisper-large-v3` → turbo; in the groups above, the Spark's large-v3, then turbo, then the Mac's Qwen3-ASR | the same |
| Japanese | `whisper-large-v3` → `qwen3-asr-1.7b` → turbo (order revisited after a comparison) | the same |
| English | `whisper-large-v3-turbo` (Spark) → `qwen3-asr-1.7b` (Mac) → `faster-whisper` turbo; in the groups above, the Spark's large-v3 comes before the Mac | none (English captions) |

The Spark default for translation is Gemma 4 for every language in v1 (council, 2026-10-14). The
reason then was that it was resident with two slots; since local-ai's 44l (2026-11-12) it loads on
demand and Qwen3.6 stays loaded, and Dan kept Gemma for the quality already seen, so a run may
wait for its load or for a `no_fit` refusal (Q&A item 56). The only Qwen chat model on the Spark
besides Qwen3.6 is the coder.

### 11.3 Chinese script

A per-track script setting, Traditional or Simplified, converted with OpenCC (`opencc-purepy`)
on cue text, never on words (conversion changes text length). The conversion is recorded as a
derived `cues` rendition with engine `opencc:<config>`. Defaults: Cantonese → Traditional (HK);
Mandarin → Simplified unless the user chooses Traditional (TW).

## 12. Building cues

Pure code in `vid2sub.subs.build`, from normalised words (§9.2), segments, VAD regions, the
language and the rules.

### 12.1 Invariants

Times are integer milliseconds; `0 ≤ start < end`; cues sorted; no overlaps; text uses `\n` for
line breaks and never contains a blank line.

### 12.2 Rules (defaults from Netflix's timed-text style guides, user-adjustable)

| | English | Japanese | Chinese (both) | Cantonese |
|---|---|---|---|---|
| Line width (EAW units: wide/fullwidth = 2, others = 1) | 42 | 26 (13 full-width) | 32 (16) | 32 (16) |
| Lines per cue | 2 | 2 | 2 | 2 |
| Reading speed for lint (chars/s) | 20 | 4 | 9 | 9 |

- Duration 833 ms to 7 s; minimum gap 2 frames (84 ms); a gap under 500 ms is closed by
  extending the earlier cue to the later start minus the minimum gap.
- **Reading speed never splits or merges cues.** It only extends a cue into a following gap and
  produces a lint warning. Verbatim Japanese can't meet 4 cps, so its warning is informational.

### 12.3 Breaking text

- Cues break at sentence punctuation and pauses, then at the width limit.
- Two lines are balanced. Space-delimited languages break at spaces; CJK breaks between characters
  following kinsoku rules (no line starts with closing punctuation such as `、。，．！？）」』…ー`;
  no line ends with opening brackets).
- Chinese lines don't end with `，` or `。`.

### 12.4 Unaligned and suspect text

- An unaligned segment's time is split across its cues in proportion to characters; the cues are
  flagged `est`.
- **Hallucinations are flagged, never deleted:** known phrases per language
  (ご視聴ありがとうございました, 字幕由Amara.org社区提供, "Thank you for watching", …), words
  inside VAD non-speech, and segments with high compression ratio or no-speech probability where
  the engine reports them. Flagged cues show in the editor (§20).

### 12.5 Flags

A cue's `flags` may hold `est`, `halluc`, `cps`, `width`, `duration`, `stale`, `untranslated`,
`edited`. Lint flags are recomputed, never stored as truth.

## 13. Translation

### 13.1 Providers (chatlas, Dan, 2026-10-14)

- `ChatOpenAI` for OpenAI itself (Responses API).
- `ChatOpenAICompletions` for every other OpenAI-compatible server: the Spark's llama-swap, LM
  Studio, vLLM and Ollama. (`ChatOllama` calls `/api/tags` when constructed and refuses anything
  that isn't Ollama.)
- **A fresh Chat per batch** (`chat_structured` adds turns to the Chat it's called on). At most
  `concurrency` batches in flight per model (default 1; 1 for the Spark).
- Thinking is switched off per request through the model entry's `request_extra`
  (`extra_body={"chat_template_kwargs": {"enable_thinking": false}}`), which llama.cpp honours.
- No tools are registered. Each item's length is capped. Output is treated as untrusted text
  (§6.3).

### 13.2 Batches

- About 40 source cues per batch, with up to 5 cues of context before and after, marked
  read-only.
- **A translation item covers one or more contiguous source cues:** `{"src": [ids…], "text": …}`.
  Japanese → English often reorders across cues, and strict one-to-one forces distortion.
- **The JSON schema is built per batch:** `src` items are `Literal[<this batch's ids>]`, so
  llama.cpp's grammar (which converts `response_format.json_schema.schema`) admits only real ids.
  A pure validator then checks the items partition the batch's ids in order.
- Each item gets `max_chars = min(2 × line width, reading speed × duration of its src cues)`,
  stated in the prompt so the model condenses.
- On a validation failure: retry once at half the batch size, then one cue at a time with
  context.

### 13.3 Prompt

A system prompt naming the source and target languages, the subtitle style (concise, natural,
no notes or explanations), the show's description and glossary entries with their preferred
translations (§16). No file names or titles.

### 13.4 Timing and pairing

- A translation cue's time is the span of its `src` cues, unless the user detaches it. An item
  longer than two lines, whose `src` cues are more than a second apart, or that would last longer
  than §12.2's 7 s is split back over its `src` cues: at sentence and clause breaks, in proportion
  to each cue's share of the source text, each part timed to its own cue. With fewer places to
  break than cues, the parts go to runs of cues between the widest gaps. Reading speed never
  triggers the split: `max_chars` (§13.2) is asked of the model, not enforced (§12.2). Every
  translation cue keeps §12.2's line width, lines and longest duration, with two exceptions: text
  with nowhere to break stays one cue over its span, flagged by the editor's `duration` lint, and
  a one-cue part too long for two lines is wrapped into more lines of the width, never cut (Dan,
  2026-11-02, after M1's exit test showed 218-character cues spanning silences; Q&A items 36 and
  39–41).
- Translation cues have their own ids. Each records `src` and `src_sha`, a hash of its source cues'
  text when translated.
- **Stale:** any `src` id is gone from the source head, or `src_sha` no longer matches, or the
  glossary hash or translation model changed. Stale cues are flagged; **Retranslate stale**
  re-runs them. A line with no `src` (one imported from a subtitle file, which no translator
  made) is never stale and Retranslate stale never replaces it; source cues no imported line
  overlaps in time still get a translation (Dan, 2026-11-04, [Q&A item 45](2026-10-14-vid2sub-qa.md)).
- **A translation the user edited is never replaced automatically** (`edited` flag, derived from
  the rendition lineage).

### 13.5 Edit effects on pairing

- **Split** a source cue: both halves get new ids with `from: [old]`; translations pointing at the
  old id re-point to both halves and are flagged.
- **Merge:** one new id; the translations of either part are concatenated and flagged.
- **Delete:** the id leaves every `src`; a translation left with an empty `src` is deleted.
- **Insert:** the new cue is `untranslated`.
- **Nudge:** translation times follow the source unless detached.

## 14. The sidecar and data model

### 14.1 File

`<video stem>.vid2sub.jsonl` next to the video (Dan, 2026-10-14). JSON Lines: a header, then one
immutable record per line. Records are never edited or removed; a merge of two writers is the
union of their records by id.

### 14.2 Records

```
L1  {"schema":"vid2sub/sidecar@1","video":{"name","size","quick_sha256","duration_ms"}}
Ln  {"type":"identity","sha256","at"}                       # full hash, appended when known
Ln  {"type":"rendition","id","parents":[ids],"track","body":{…}}
Ln  {"type":"head","track","rendition","by":"auto|editor|external|import|user","at"}
Ln  {"type":"projection","path":"<basename>","format":"srt|ass","track","rendition","sha256","at"}
```

- **`id`:** `r_` + the first 16 hex of the SHA-256 of the record's canonical JSON without `id`.
- **`track`:** a BCP-47 key (`ja`, `en`, `zh-Hans`, `zh-Hant`, `yue-Hant`) plus `sdh`/`forced`
  flags; `null` for transcripts. File names are derived from it (§15.1).
- **Paths are basenames only.** No absolute paths or host names are stored.
- The header holds only what can't change for this file. The audio track and timeline offset are
  per run, so they live in each transcript's `inputs`.

### 14.3 Rendition bodies

- **Transcripts use `recordings`' envelope exactly:** `schema: "recordings/rendition@1"`, `kind:
  "transcript"`, `engine`, `model`, `version` (§9.6), `created_at`, `inputs` (`dict[str, str]`:
  `audio_sha256` of the decoded 16 kHz mono WAV, `video_quick_sha256`, `audio_track` and
  `timeline_offset_ms` as strings), `meta` (word probabilities, avg_logprob, no_speech_prob,
  compression ratio, per-chunk language, VAD regions, untimed counts, pipeline details), and
  `payload` = `recordings`' `TranscriptPayload`: `{language, segments: [{start, end, speaker:
  null, speaker_name: null, embedding_key: null, text, words: [{word, start, end}]}]}`, times in
  seconds with millisecond precision. Every transcript body is
  validated in CI against a vendored copy of `recordings`' `rendition.schema.json`, recorded with
  its commit (§22.3). `recordings` could import these as they are.
- **Cue tracks use vid2sub's own body:** `schema: "vid2sub/cues@1"`, `kind: "cues"`, `engine`
  (`vid2sub` built from a transcript, `translate:<model>`, `editor`, `external`, `import`,
  `opencc:<config>`), `model`, `version`, `created_at`, `inputs`, `meta`, and
  `payload: {language, script, glossary_sha?, cues: [Cue]}`, where

  ```
  Cue = {"id": "c7Hq2", "start_ms": int, "end_ms": int, "text": "a\nb",
         "w": [i, j]?,          # word index range in the transcript (source tracks)
         "src": [ids]?, "src_sha"?,   # translation tracks
         "from": [ids]?,        # split/merge lineage
         "detached"?, "flags": [...]?}
  ```

  Cue ids are random, unique per track and never reused; SRT numbers are for display only.

### 14.4 Heads

- Each track has an explicit head: the rendition named by its latest `head` record.
- **A machine rendition (`auto`) never moves a head that an `editor`, `external`, `import` or
  `user` head set** without the user confirming.
- If two heads for a track name renditions where neither descends from the other (two writers
  diverged), the track is in **conflict**; the editor shows both and the user picks.

### 14.5 What a Save writes

One `cues` rendition per changed track (`engine: editor`, parent = the head its edits started from), a `head`
record for each, then for each projected file a `projection` record (with the hash of the bytes
about to be written), then the subtitle files (§15.2). Unsaved edits live in the tab, with a
`localStorage` draft for crash recovery (wrapped in try/catch) and a warning on close. Restore
replays the draft's steps through the server's rules one at a time, leaving out a retranslation,
an edit to a cue the restored episode doesn't have and the undo or redo of either, and it stops
at the first step that is refused or changes nothing, keeps the draft and says how many steps
were restored (Dan, 2026-11-10; Phase 2 Decisions 27 and 31).

### 14.6 Write protocol

- Read the sidecar and its hash. Build the new content (existing lines + new records). Write it
  with `safe_write()` (§6.6). Just before replacing, re-read the hash; if it changed, merge (union
  by id, keeping existing order and appending new records) and retry.
- **A truncated last line** is ignored and reported. **Any other line that doesn't parse** stops
  the write: vid2sub never overwrites a sidecar it can't read, and tells the user.
- In the Pages editor, the same logic runs in Python on text React hands it; React re-reads the
  file before writing through the File System Access API (§21).

### 14.7 Size

About 400 KB of words for a 45-minute episode, plus about 50 KB per saved version. Compaction is
later.

## 15. Subtitle files

### 15.1 Naming (Dan, 2026-10-14: next to the video, Plex/Jellyfin style)

`<video stem>.<code>[.sdh][.forced].<srt|ass>`, with `<code>` mapped from the track's BCP-47 key:

| Track | File code | Why |
|---|---|---|
| `en` | `en` | |
| `ja` | `ja` | |
| `zh-Hans` (Mandarin, Simplified) | `zh-CN` | recognised by Jellyfin; Plex to verify (§29) |
| `zh-Hant` (Mandarin, Traditional) | `zh-TW` | the same |
| `yue-Hant` (Cantonese) | `zh-HK` | Jellyfin doesn't recognise `yue`; Plex documents ISO 639-1/2, which has no `yue` (council) |

`yue` stays in the sidecar. M1's exit test (§25) checks every code in Plex and Jellyfin.

### 15.2 Writing

- SRT is always written, ASS when ticked (Dan, 2026-10-14).
- vid2sub serialises with pysubs2's `to_string()`, normalises to LF and UTF-8 (BOM optional), and
  **writes those bytes itself** with `safe_write()`; the projection record's hash is of those
  bytes. (pysubs2's `save()` writes CRLF on Windows, which would make hashes differ by OS.)
- Canonical text: `\n` line breaks, no blank lines, `<i>` as the only markup carried through.
- **ASS:** a default style (an outlined sans with CJK fallbacks, bottom centre). When re-writing a
  vid2sub-written ASS that was styled elsewhere, the existing Script Info, Styles and any events
  vid2sub can't match are kept, and only matched Dialogue events are regenerated. A style-only
  edit isn't a cue edit.

### 15.3 External edits and other people's files

- **Only files with a projection record are vid2sub's.** On open, each is checked:
  - missing → re-projected on the next Save;
  - hash matches → nothing to do;
  - hash differs → parsed and compared with the projected rendition at the format's precision
    (ASS rounds to centiseconds). If the cues differ, an `external` rendition is appended (parent
    = the projected rendition, ids recovered by aligning time and text) and becomes the head;
    the editor says so.
- **A subtitle file with no projection record is someone else's** (Bazarr, a fansub, a download):
  never imported or overwritten automatically (§6.6). **Skip existing** applies per target
  language: a target whose file already exists is skipped (Dan, 2026-10-14).

### 15.4 Import an existing subtitle file (Dan, 2026-10-14)

**Import** loads an SRT or ASS as a track: read with `utf-8-sig`, falling back to
charset-normalizer (GBK, Big5 and Shift-JIS are common). The language comes from the file name's
code or the user's choice. It becomes an `import` rendition and, if it's the source language, the
source head. It has no word timings (no word highlighting); it can be edited and translated like
any track. Subtitle tracks embedded in MKV files are not in v1.

## 16. Glossary

Names get misheard and romanised inconsistently across a season (council, 2026-10-14). A glossary
file per show folder, `vid2sub.glossary.toml`, written by the user or from the editor's Save:

```toml
description = "Detective Conan, a Japanese anime about a teenage detective"
[terms]
"工藤新一" = "Shinichi Kudo"
"毛利蘭" = "Ran Mouri"
```

- **Transcription:** the source-side terms become Whisper's prompt (a comma-joined list, never
  instructions; `audio-router`'s lesson) or Qwen3-ASR's context. The Spark's whisper.cpp ignores
  the prompt under `max_context = 0` (§9.3, [Q&A item 55](2026-10-14-vid2sub-qa.md)), so there the
  glossary helps translation only.
- **Translation:** the description and term pairs go into the system prompt.
- Its hash goes into translation versions and staleness (§13.4).
- It is user content, so editor saves write it with `safe_write()` and only in a folder the user
  added.

## 17. Jobs and the queue

### 17.1 Model

- Jobs live in the engine's memory (Dan, 2026-10-14), owned by the engine, not the browser tab:
  closing a tab doesn't cancel a job; reopening shows progress. When the engine exits the list is
  gone; finished results are already on disk.
- One worker runs one job at a time (the Spark's whisper serves one request at a time anyway).
- Job states: `queued → running(stage, chunk i/n) → done | failed | cancelled`. Queue states:
  `running | paused(reason)`.

### 17.2 Stages

resolve → probe → hash (streaming, alongside) → decode → VAD → chunk → transcribe (per chunk) →
build cues → translate (per target) → write. A transcript rendition is appended only when every
chunk has finished.

### 17.3 Failures

- **Connection errors pause the whole queue** (refused, reset, tunnel down, the laptop slept)
  with a **Resume** button, instead of failing every remaining episode in turn (council). Resume
  restarts from the failed chunk. So does a season's folder that can't be reached (a NAS share
  that dropped). While paused for either, the app checks the server or the folder on a backoff,
  30 s up to 15 min, for up to 2 hours, keeping the machine awake, and resumes by itself when it
  answers; a person's own Pause waits for Resume (Dan, 2026-10-25).
- Other errors fail only that job, with a hint that names the fix:
  - connection refused → "is `make tunnel` running?" (linking local-ai's how-to); for
    local-ai's speech service, "is `make speech` running on the Spark, and was `make tunnel`
    started after pulling local-ai's phase-2a?" (Phase 2, Task 20);
  - 401 → "`SPARK_API_KEY` isn't exported in the shell vid2sub started from; restart it from one
    that is";
  - 413 → "chunk too large for this server";
  - timeouts and 5xx → two retries with backoff, then fail;
  - yt-dlp bot check → "upgrade yt-dlp".
- **Cancel** stops between chunks and kills child processes.

### 17.4 The Spark's refusals, and what local-ai's Phase 3 adds

- Once local-ai's Phase 3 lands: accept a model's name or its role alias; record `x-spark-model`
  (§9.6).
- On a refusal (a 409, or a 503 `gate_down`, with `error.code`): `loading`, `no_fit`,
  `held_by_brake`, `gate_down`, `restarting`, `draining` and `llama_swap_down` are waited out like
  a dropped connection, and the queue pauses, showing the refusal's code, once
  `wait_on_connection_s` is spent (local-ai #41; a deploy is when the last three fire). The wait is the body's top-level
  `retry_after_s`, else the `Retry-After` header, else vid2sub's own backoff (local-ai #42).
  `footprint_suspect`, `load_failed` and `not_downloaded` stay failures: waiting won't fix them.
- 429 from per-key concurrency → honour `Retry-After`.
- **Never fall back** to another model or to the cloud.
- Refusals arrive from local-ai's front now (its Phase 2a) and are waited out as above; what still
  waits for its Phase 3 is the role aliases and `x-spark-model`. A refusal that waiting won't fix
  is a plain error whose reason is in local-ai's `make status`; the hint says so.

## 18. CLI

vid2sub is a Python command-line application (Dan, 2026-10-14). Everything the web app does to
generate, translate and write subtitles is a CLI command, so batches that would be tedious in the
UI run from a terminal or a script.
- **Entry point:** the package's `[project.scripts]` entry, `vid2sub = "vid2sub.cli:main"`; it
  also runs as `python -m vid2sub`.
- **Nothing extra needed:** the CLI needs neither Node nor the built frontend. Only `serve` needs
  `www/ui.js`, and without it `serve` refuses with "build the frontend first" (§23.5).
- **No arguments:** `vid2sub` alone prints help.

### 18.1 Commands

- `vid2sub run INPUT… [options]`: the whole pipeline for each input (probe, detect, transcribe,
  build cues, translate, write).
  - **INPUT** is a video file; a folder (its videos sorted by `SxxEyy` when present, else by name;
    `--recursive` descends into subfolders); a YouTube URL; or `--from-file LIST` (one input per
    line, `-` for stdin).
  - **Options:** `--from LANG|auto` (default `auto`), `--to LANG…` (default from `vid2sub.toml`;
    `--to none` writes source-language captions only), `--model ID`, `--translate-model ID`,
    `--format srt|ass…`, `--script hant|hans`, `--glossary FILE`, `--audio-track N|LANG`,
    `--keep-video`, `--skip-existing` (per target language, §15.3), `--overwrite-foreign`,
    `--vad-threshold N` (§8.6), `--allow-cloud`, `--dry-run`, `--json`.
  - **Unattended detection:** with `--from auto` and no `--model`, each input is detected and
    routed as on the Review screen (§10, §11.2), without asking. The sampled files' choices apply
    to the rest of their folder. `--on-uncertain proceed|skip|stop` (default `skip`) decides what
    happens to a file whose detection is low-confidence or ambiguous between Mandarin and
    Cantonese. Skipped files are listed at the end, each with the command that would run it.
  - **One input at a time** (§17). Ctrl-C stops cleanly between chunks and exits 75. Re-running the
    same command with `--skip-existing` carries on where it stopped, because finished targets'
    files exist.
  - **Connection errors** (§17.3) are retried with backoff for up to `--wait-on-connection
    DURATION` (default 10 min), then the command exits 75, instead of failing every remaining
    file.
- `vid2sub detect INPUT… [--json]`: the Review table without running anything. It shows duration,
  audio tracks, the detected language and confidence, the suggested models, and what `run` would
  do. The CLI's version of §10.
- `vid2sub translate INPUT… --to LANG… [--stale-only] [--translate-model ID] [--glossary FILE]
  [--allow-cloud]`: translate the current source tracks of videos that already have a sidecar
  (folders accepted).
- `vid2sub import SUBFILE --video VIDEO [--lang LANG]` (§15.4).
- `vid2sub write INPUT… [--format srt|ass…] [--merge SIDECAR]`: re-write the subtitle files
  from the sidecar's current versions. Uses: adding ASS later, or after a Pages save in a browser
  that could only download: `--merge` first adds the downloaded sidecar's records to the one next
  to the video (refusing one made for another video), so nothing written since is lost (Dan,
  2026-10-25).
- `vid2sub models [--json]`: the catalog, with which models are usable on this machine now and
  why the others aren't.
- `vid2sub serve [--port N] [--no-browser] [--config PATH | --demo]`: start the local web app and
  open the browser through the token redirect (§6.1). `--demo`, exclusive with `--config`, serves
  a fresh copy of the demo episode and reads no vid2sub.toml (§22.7). (`recordings` never opens a
  browser; vid2sub is a desktop tool.)
- `vid2sub doctor [--json]`: tools and versions, extras, MLX/CUDA, endpoints reachable, keys
  present (presence only), cache size.
- `vid2sub config init`: prints a starter `vid2sub.toml`.
- `vid2sub cache clear`.

### 18.2 Output and exit codes

- **In an interactive terminal:** a progress bar per file, redrawn in place: its stage, chunk n/N
  or batch n/N, elapsed time, speed (× real time) and time left, titles included (titles reach
  only an interactive terminal, §6.8); a line per finished stage stays above it; and a summary
  table at the end listing what was done, skipped and failed, with reasons (Dan, 2026-10-30).
- **Not a terminal:** a plain line per file and stage, no redrawing.
- **`--json`:** JSON Lines events (ids, stages, counts, error kinds) for scripts, never titles or
  paths.
- **Exit codes** follow sysexits, as in `audio-router`: 0 everything done, 1 at least one input
  failed, 64 usage, 69 unavailable (a tool or endpoint), 75 temporary (interrupted, connection),
  78 configuration.
- **Writes by default.** Writing is the point of `run` (unlike `audio-router`'s `--apply` verbs);
  `--dry-run` prints the plan, and foreign files are protected (§6.6).

### 18.3 The CLI and the web app share everything

- **One core:** both call it, and nothing about generating subtitles exists in only one of them.
- **Shared files:** a sidecar the CLI writes opens in the editor, and an editor save is picked up
  by `vid2sub translate --stale-only`.
- **Running both at once is safe:** a `serve` session and a CLI batch can touch the same files,
  because of the sidecar's compare-and-swap (§14.6). Inside the app every write to a sidecar
  takes one lock per sidecar; between the app and a CLI run, only the moment between the last
  re-read and the rename is unguarded (Dan, 2026-10-25).

## 19. The local web app

### 19.1 Server

- **FastAPI shell** (`web/app.py`): `/auth`, `/healthz`, `/media/{token}` (FileResponse with Range,
  §6.3 headers), the Shiny app mounted at `/` last, wrapped as
  `HostGuard(WriteGuard(TokenGuard(api)))` (§6.1, §6.2).
- **shinyreact** (`web/server.py`): `ReactApp(server)` is called in that file (with `page_react(src_dir=WWW)`,
  rendered once at import; §6.2). Outputs are `@reactive_output` JSON values from pure view functions;
  progress uses `send_message`. An unset input is a silent exception the client treats as
  pending; an explicit null clears a pane (`recordings`' pattern).
- **Backend** (`web/backend.py`, §3.3): the server calls `LocalBackend` or `BrowserBackend`; a
  `capabilities` output tells React which controls exist (path box or folder picker; Generate or
  not; Save to disk or Download).

### 19.2 Screens

- **Top bar:** whether this is the local engine or the browser editor (from `capabilities`, not a
  toggle), engine status (Spark reachable, keys present or missing, never values), theme switch.
- **Add** (local only): paste paths, **Browse** (the in-app file browser, §6.5), a YouTube URL with
  **keep video**. Folders add their videos sorted by `SxxEyy`.
- **Review** (§10): one row per file: name, duration, audio track, detected language and
  confidence ("Mandarin or Cantonese?" when needed), transcription model (catalog one-liner),
  targets (default `en`), formats, Chinese script; inherited rows marked; "apply to all";
  **Allow cloud models for this run** (unticked every time); Start.
- **Jobs:** per-stage and per-chunk progress ("transcribing 7/11"), cancel, the paused banner
  with Resume, errors with fix hints, **Open in editor**.
- **Editor** (§20).
- **Settings drawer:** the configured endpoints and models from `vid2sub.toml` (read-only), with
  **Test** (lists the server's `/v1/models`); a typed key for endpoints that allow one (§5.3);
  per-session defaults (targets, formats, cue rules); **Copy settings** (TOML).
- **Models:** the catalog, marked with what's usable on this machine now and why not otherwise.

### 19.3 Look and accessibility

- From `recordings`: `_brand.yml` → `scripts/brand_css.py` → shadcn tokens; shadcn `radix-nova`;
  Atkinson Hyperlegible and Mono served locally; light and dark themes. NYC blue `#236192` is the
  working colour (`#6CA6D9` in dark mode) and NYC orange `#F26522` the accent (Dan, 2026-10-14).
- Orange on white is 3.1:1, so orange marks bars and backgrounds (the current cue's left bar),
  never text.
- `aria-current` on the current cue; a polite live region for job progress; every action reachable
  by keyboard; visible focus.

## 20. The editor

- **Player** on the left: the video when the browser can play it, else the playback audio with
  **Make preview copy** (§8.8); a caption overlay redrawn live as cues change, showing source,
  translation or both.
- **Cue list** on the right, one row per source cue with its translation alongside (§13.5): number,
  time, source text, translation, flags as badges (reading speed, width, duration, `est`, `halluc`,
  `stale`, `untranslated`). The current cue is marked with the orange bar; the word being spoken is
  highlighted from the transcript's word times. Rows follow playback unless the user turns that off.
- **Editing:** edit text; set start or end to the playhead; nudge ±100 ms (±500 ms with Shift);
  split at the caret; merge with the next; insert; delete; undo and redo. Edits run through the
  pure `subs.edit` operations on the server (in Pages, in Pyodide), so edit rules exist once.
- **Retranslate:** the current cue, the selection, or everything stale (§13.4).
- **Find and replace** across tracks, with "add to glossary".
- **Practice aids:** loop the current cue; playback at 0.75×, 1× and 1.25×.
- **Keyboard model, safe with CJK input methods:**
  - *Navigate mode* (default): Space play/pause, J/K/L shuttle, ↑/↓ previous/next cue, `[` and `]`
    set start/end to the playhead, Alt+←/→ nudge, Enter to edit the selected cell.
  - *Edit mode:* typing goes to the text; only Ctrl/⌘ chords act (⌘↵ commit, ⌘⇧S split at caret,
    ⌘M merge with next); Esc returns to navigate mode.
  - Keydown events are ignored while `event.isComposing` (or keyCode 229), so committing an IME
    candidate with Enter never triggers an action.
- **Save** writes a version (§14.5). The version-history UI is later; the data is kept.

## 21. The Pages editor

Dan, 2026-10-14: the Pages site is a working subtitle editor with no install, plus a sample clip.

- **Build:** Shinylive 0.8.12 (assets 0.10.15, Pyodide 0.27.7, Python 3.12.7, pydantic 2.10.5),
  pinned through `scripts/shinylive_local.py` as in `recordings`. The app bundles
  `vid2sub.subs`, `vid2sub.catalog`, `vid2sub.parse`, `web/server.py` with `BrowserBackend`,
  shinyreact, and vendored wheels of pysubs2, opencc-purepy and charset-normalizer, so the site
  never fetches from PyPI. Pyodide loads packages only for imports in the app directory's top-level
  `.py` files, so `pages/app.py` imports them at the top and lists them in `requirements.txt`.
  There is no FastAPI (Shinylive's Starlette is 0.38).
- **Opening files:** `FolderPicker` from `meanwhile`, with `showDirectoryPicker({mode:
  'readwrite'})` in Chrome and Edge (a file handle has no parent, so the user picks **the
  folder**) and `<input webkitdirectory>` (read-only) in Safari and Firefox.
- **Python runs in a Web Worker,** so file handles stay in React. React reads the sidecar,
  subtitle and glossary files as text and hands them to Python; the video plays from a blob URL;
  video bytes never enter Python (wasm32 has a 4 GB address space). Identity uses a quick hash
  computed in JS (§8.3).
- **Saving:** in Chrome and Edge, Python returns the new file contents and React writes them next
  to the video, re-reading the sidecar first (§14.6). In Safari and Firefox, Save offers downloads
  of the subtitle files and of the whole sidecar.
- **Hidden in Pages:** Add, Review, Jobs, engine settings. A banner says "Generating subtitles
  needs the local app — Install →".
- **Demo:** a public-domain clip (non-English, so translation shows) with a canned sidecar and
  subtitles, credited in `demo/CREDITS.md`. Only `demo/` is exported.
- **Origin rules** in §6.9.

## 22. Testing

### 22.1 Conventions

pytest, with test names as sentences (`test_a_machine_rendition_never_moves_an_editor_head`).
Guard tests must fail without their fix (verified by reverting). `--import-mode=importlib`;
fixtures are synthetic or public-domain only. Vitest for pure frontend logic; Playwright for e2e,
with `data-testid` selectors.

### 22.2 The pure core

Heavily unit-tested:
- cue building for English, Japanese, Mandarin, Cantonese and Cantonese–English code-switching;
  unaligned segments; U+FFFD; hallucination flags; the §12.1 invariants (property-based tests);
- SRT/ASS round-trips, LF bytes and hashes on every OS, ASS centisecond comparison and style
  preservation;
- naming codes;
- sidecar append, merge, heads, conflicts, truncated last line, refusal of an unparseable line;
- external-edit detection and id recovery;
- import with GBK, Big5 and Shift-JIS fixtures;
- the translation partition validator and staleness rules;
- edit operations and their pairing effects (§13.5).

### 22.3 Contracts and parsers

- Every transcript body validates against the vendored `recordings` `rendition.schema.json`.
- Each parser has fixtures recorded from the real server or library (whisper.cpp v1.9.4 with and
  without DTW, OpenAI `whisper-1`, local-ai's speech service for the OpenAI parser,
  faster-whisper), on public-domain audio, committed with how they were recorded.

### 22.4 Engines, translation, security

- Fake servers on real sockets (as in `recordings`) for whisper.cpp and OpenAI shapes: 401,
  connection refused, redirect (must not be followed), 413, 429 with Retry-After, Phase 3 error
  codes. Assertions: the upload's file name is `chunk-NNNN.flac`; the chunk has no metadata tags;
  keys go only to the declared origin.
- A fake OpenAI-compatible server enforcing `json_schema` for translation, including partition
  failures and the retry path.
- `make_client` is the only constructor of openai/httpx/chatlas clients (an AST test);
  `allow_cloud` is enforced.
- HostGuard and WriteGuard tests copied from `recordings`; TokenGuard tests; CSP headers present;
  hostile SRT/ASS/titles render as text (Playwright); symlink and foreign-file refusals;
  `safe_component()` on Windows names on every OS; the subprocess environment allowlist.
- Demo isolation with an audit hook, as in `recordings`.

### 22.5 Media

Tiny clips generated in CI with ffmpeg `lavfi`: speech-like tone and silence, an MKV with an audio
delay, several audio tracks with language tags, a title in the metadata. Checks: track picking,
the timeline offset, chunk boundaries, stripped tags.

### 22.6 Platform and runtime jobs

- **Pyodide:** the `subs/` tests run inside the real Pyodide 0.27.7 through a Node harness (the
  council's verification took ~10 s).
- **Floor:** Python 3.12 with pydantic 2.10.5.
- **Purity:** an import-graph test for `subs/`, `catalog.py` and `parse/`.

### 22.7 End to end

- Playwright against `vid2sub serve --demo` (a canned engine over a copy of `demo/`) on a free
  port, polling `/healthz`, with the token flow scripted.
- The Pages site served under `/vid2sub/` by `rangeserver.py`, reached through the Shinylive
  iframe, failing on any console error or any request outside the prefix (`recordings`' `Watch`).

### 22.8 Live tests

Opt-in by environment variable (`VID2SUB_LIVE_SPARK=1`, `VID2SUB_LIVE_MLX=1`, and
`VID2SUB_LIVE_SPEECH=1` for local-ai's speech service, which is up only by hand: Q&A item 71): a
public-domain clip through the real Spark, its speech service or the Mac engine.

## 23. CI, releases and distribution

### 23.1 Hardening (as in `recordings`)

Every action pinned by SHA with a version comment; `persist-credentials: false`; per-job
`permissions` and `timeout-minutes`; `ubuntu-24.04`; uv pinned with `UV_FROZEN=1`; Node 22 from
`.nvmrc`; gitleaks pinned and checksum-verified, scanning the whole history, and the leak check
over every tracked file and every commit since the baseline Dan set (Q&A item 65); Dependabot on
Fridays, with a week's cooldown.

### 23.2 `ci.yml`

`python` (Ubuntu 24.04 on x86 and Arm, macOS 15 and Windows × Python 3.12 and 3.14 for the
core), `floor`, `pyodide`,
`frontend` (typecheck, Vitest, build), `e2e`, `leaks`, `shellcheck` (the git hooks).

### 23.3 `pages.yml`

The only workflow that deploys Pages. Triggers: push to `main`, `workflow_dispatch` (Dan,
2026-10-14), and a dispatch from `release.yml` once a release is published (a release made
with `GITHUB_TOKEN` starts no `release` workflow; Dan, 2026-10-25); pull requests build and test
only. Steps: build the frontend,
the Shinylive export (assets cached by version), the demo, the package index (§23.4), the Pages
Playwright test, then `upload-pages-artifact` (with `include-hidden-files: true` for `.nojekyll`)
and `deploy-pages`. No `gh-pages` branch.

### 23.4 Releases and the install index (Dan, 2026-10-14: no PyPI)

- `release.yml` on a `v*` tag: build the frontend, then the wheel and sdist with `www/` inside,
  publish a GitHub Release with build-provenance attestations. It doesn't deploy Pages.
- `pages.yml` generates a PEP 503 simple index at `/simple/vid2sub/` linking to every release
  wheel with `#sha256=` fragments. Install and upgrade:

  ```bash
  uv tool install 'vid2sub[mac]' --index https://chendaniely.github.io/vid2sub/simple/
  uv tool upgrade vid2sub          # the index and extras are kept in uv's tool receipt
  ```

  An index named with `--index` is checked before PyPI, so a later `vid2sub` on PyPI can't
  hijack installs while the index answers (verified with uv 0.13.1 by the council). uv moves on
  to PyPI after a 404, so if the index ever goes (Pages off, the repo renamed), PyPI's `vid2sub`
  would install: Dan claims the name there with a minimal release pointing to the index (Dan,
  2026-10-25).
- A post-deploy smoke job installs from the live index on all three operating systems.

### 23.5 README

- Install per OS: uv, ffmpeg ≥6, deno ≥2.3, the right extra; Windows NVIDIA notes (cuBLAS 12).
- Configure: `vid2sub config init`, keys in the environment.
- Endpoints: the Spark (linking local-ai's tunnel how-to rather than copying the ssh command, since
  llama-swap moves behind a Unix socket in local-ai's Phase 2), OpenAI, LM Studio or Ollama for
  translation.
- The model table, generated from the catalog.
- Upgrading yt-dlp.
- **Installing the CLI** (Dan, 2026-10-14). Each way puts a `vid2sub` command on the `PATH` with
  the CLI ready; none needs Node.

  ```bash
  # as a tool, from a release
  uv tool install 'vid2sub[mac]' --index https://chendaniely.github.io/vid2sub/simple/

  # editable, from a clone: tracks the working tree, so edits apply without reinstalling
  git clone https://github.com/chendaniely/vid2sub && cd vid2sub
  uv tool install --editable '.[mac]'

  # or inside the project's own environment
  uv sync --extra mac
  uv run vid2sub run ~/TV/Show/Season\ 1 --to en
  ```

- **The web UI from a clone** also needs the frontend built once (and after frontend changes):
  `npm ci && npm run build` in `frontend/`, then `vid2sub serve` (Dan, 2026-10-14). Release wheels
  already contain it.
- The Makefile is for development; the README gives plain uv and npm commands so Windows works
  without make.

## 24. Development conventions

- **Skills:** `make skills` installs shinyreact's skills (`uvx library-skills install --claude
  --yes --skill shinyreact-build-app --skill shinyreact-convert-app`, symlinked into
  `.claude/skills` so they follow the installed package) and the shadcn skill (`npx skills add
  shadcn/ui --skill shadcn --agent claude-code --yes`). The UI is scaffolded with
  `/shinyreact-build-app` (Dan, 2026-10-14).
- **CLAUDE.md** carries `recordings`' "Check the docs, never write from memory" table (shinyreact,
  shadcn, brand.yml, Tailwind v4, chatlas, pysubs2, yt-dlp, whisper.cpp server) and its rules:
  React stays external (`window.shinyreact.React`; two copies make every hook silently return
  nothing); `www/ui.js` is build output; `ReactApp(server)` lives in `web/server.py`. Commits and
  PRs say which docs or skills were checked.
- **Upgrading shinyreact:** `recordings`' procedure (both pins, `make skills`, `.nvmrc`, the
  example toolchain versions, the bundled React minor).
- **Makefile targets** follow `recordings`: `setup`, `skills`, `build`, `test`, `e2e`, `demo`,
  `pages`, `pages-serve`, `pages-test`, `brand`, `schemas`.
- **Commits:** conventional with scopes (`feat(subs):`, `fix(media):`, `docs(spec):`), subjects as
  plain behavioural sentences, bodies saying what was checked.
- **Comments and docstrings:** module docstrings start with one sentence of purpose, then why;
  decisions cite the spec section and who decided; British spelling, as in `recordings`.

## 25. Milestones (Dan, 2026-10-14: the council's re-phasing)

Each milestone ends with something Dan uses. Each is also a phase of plan-driven-development (M1
is Phase 1, M2 Phase 2, and so on); the Outline at the top tracks them.

**M1: the CLI, end to end.**
- The Python CLI application, installable as a uv tool and editable from a clone (§23.5), with
  `run`, `detect`, `translate`, `import`, `write`, `models`, `doctor` and `config init` (§18;
  `cache clear` came with Phase 2).
- Behind it: `subs/`, `parse/`, `catalog.py`, `media/` (probe, identity, decode, timeline offset,
  VAD, chunking, YouTube), the endpoint engine (Spark whisper.cpp, OpenAI; Qwen3-ASR servers
  came with Phase 2), the in-process `mlx-qwen3-asr` engine, cue building, translation through
  chatlas (Spark Gemma 4), the sidecar and projections, naming, import, the glossary,
  `vid2sub.toml`, and the non-web security rules (§6.4–§6.8, §7).
- **Exit test:**
  - one Cantonese episode and one Japanese episode each produce a `.en.srt` that is watchable in
    Plex;
  - every naming code is checked in Plex and Jellyfin;
  - an English YouTube video gets English captions;
  - a whole season folder runs unattended from one `vid2sub run` command, and a second run with
    `--skip-existing` does nothing.

**M2: the editor.**
- The FastAPI shell and every web security rule (§6.1–§6.3), the shinyreact app, the editor
  (§20), retranslate and staleness, external-edit handling, the settings drawer with typed keys, a
  minimal Jobs page (paths in a text box, progress, cancel), and the playback audio with the cache
  and `vid2sub cache clear` (§8.8, §8.9; Dan, 2026-10-23, so M1's episodes have sound in the
  editor); the Spark's Qwen3-ASR through local-ai's speech service, read by the OpenAI parser
  (Q&A items 59 and 68–72).
- **Exit test:** open an M1 episode, fix lines, retranslate stale cues, save; edit the SRT in
  another editor and see it come back as an external version.

**M3: adding, reviewing, and every platform.**
- Add with the file browser and YouTube, detect → suggest → confirm, the Models page, the queue's
  pause and resume, sleep inhibition, the preview copy, `faster-whisper` on Windows and Linux;
  Add replaces the Jobs page's path box, and each job re-checks its first chunk's language.
- **Exit test:** add a season folder, review it, run it unattended; the Windows and Linux path
  passes CI and one manual run.

**M4: Pages and releases.**
- The Pages editor and demo, `release.yml`, the index, the README.
- **Exit test:** on Pages in Chrome, open a local folder, edit and save next to the video; in
  Safari, edit and download; install from the index on a clean machine.

**In parallel (local-ai, Dan's call):** the Qwen3-ASR service on the Spark (§26.1, item 7). Until
it exists, Mandarin and Cantonese use the Spark's Whisper first (Cantonese warned weak), and the
Mac's Qwen3-ASR when the Spark answers without it (§11.2).

**Later:** B (§3.3, §6.10); `vid2sub compare`, scoring models against an episode corrected in the
editor; dedicated translation models (TranslateGemma, HY-MT; a per-cue path); `mlx-whisper`,
Parakeet and local Qwen3-ASR on CUDA; embedded MKV subtitle tracks; YouTube's player in the editor
(it would need a CSP exception); speaker labels; the version-history UI; sidecar compaction.

## 26. Items for other repos

### 26.1 For local-ai's plan (paste-ready; Dan decides)

*From vid2sub's design (2026-10-14), relevant to the Backlog's "subtitles and translation".*

*(2026-11-10, local-ai's status, on its `phase-2a` branch: item 5, DTW, is still open. Item 7 is
built as a by-hand speech service outside local-ai's gate, not an engine kind, and on a Mandarin
TV drama Qwen3-ASR looped and missed dialogue, so it isn't relied on. Item 8, Whisper large-v3, is
in local-ai's registry on demand from its next deploy, for Japanese and Korean. Item 9: Qwen3.6
becomes local-ai's always-loaded chat model at that deploy, with two slots, and Gemma goes on
demand. New: from that deploy, whisper-server runs with `--max-context 0` for every client,
the other half of [Q&A item 55](2026-10-14-vid2sub-qa.md).)*

1. **Batch whisper (Phase 3):** give it a role of its own (`stt-batch`), and have render pick
   Open WebUI's speech model by the `stt` role rather than "exactly one transcription model"
   (`render.py:324`). Not urgent for vid2sub: whisper-server serves one request at a time and
   vid2sub sends chunks of at most 5 minutes, so voice input waits for one chunk at most.
2. **Speech comparison:** add Mandarin, Cantonese and Japanese samples. Parakeet TDT v3 covers 25
   European languages only, so the batch path keeps a Whisper model for CJK.
3. **Endpoint reference:** note that turbo doesn't support Whisper's `translate` task.
4. **`spark keys create vid2sub`** in a batch access group (S08). LiteLLM's hook should cover
   multipart `/v1/audio/transcriptions` (inline refusals, `x-spark-model`, `wait_for_fit_s`).
5. **DTW on the batch instance:** `--dtw large.v3.turbo` **and** `--no-flash-attn`. v1.9.4 turns
   flash attention on by default and whisper.cpp then disables DTW (`src/whisper.cpp:3791`). Both
   are startup-only and not in render's ALLOWED list (`render.py:82`). Measure speed and
   re-measure the footprint.
6. *(Dropped: `--vad-model`. vid2sub runs Silero before uploading. If another client wants it,
   the VAD file is a pinned `source` field render passes, like `mmproj`, never an `args` path.)*
7. **Qwen3-ASR-1.7B + ForcedAligner-0.6B:** a new engine kind (the registry knows only llama.cpp
   and whisper.cpp, `registry.py:13`; render treats any other engine as llama.cpp,
   `render.py:117`). Built like the diarization wrapper: FastAPI, torch on aarch64/sm_121, sources
   of several files from two repos, its own ALLOWED list, returning `verbose_json` with top-level
   words (the shape `mlx-qwen3-asr serve` uses; *built by hand as local-ai's speech service, in
   OpenAI's shape, which vid2sub's OpenAI parser reads: Phase 2, Task 20*). About 8 GiB
   (estimate). With the coder loaded only
   9 GiB is free for a load (min(117−84−24, 102−84)), and render warns that everything loaded at
   once would leave 25 GiB, under the 28 GiB warn line. First check whether vLLM already serves
   its text (vLLM serves Qwen3-ASR but refuses `verbose_json` and returns no words for it).
8. **Whisper large-v3:** its own on-demand model (~4 GiB; one whisper-server serves one model),
   only if vid2sub's comparison shows it beating turbo on Japanese.
9. **Translation:** an on-demand translation model, so zh/yue → en doesn't queue on the coder's
   single slot. Compare TranslateGemma 12B and HY-MT1.5 / Hunyuan-MT-7B through `spark try`
   against Qwen and Gemma.

### 26.2 For recordings

- vid2sub's transcripts use `recordings/rendition@1` and `TranscriptPayload` exactly (§14.3);
  `recordings` can import them later.
- vid2sub writes the first real YouTube source and video → audio extraction. They're shaped for
  copying: the YouTube source as `Source.fetch(ref, workdir) → Fetched` with
  `time_source="published"`, the Spark client mirroring `Backend.transcribe(audio, *, vocabulary)`
  with the SDK in one module and the parser pure, engine names `whisper.cpp` etc.
- yt-dlp now needs deno (≥2.3) for YouTube; `recordings`' spec doesn't mention it.

## 27. Council review, 2026-10-14

Dan asked for a council before the spec. Five reviewers read the design draft and Dan's related
repos: **goal-fit and scope**, **technical feasibility** (each claim checked against current
sources; it ran the pure core inside Shinylive's Pyodide and tested uv against a redirecting
index), **security and privacy red team**, **data model and subtitle correctness**, and
**ecosystem and the Spark**. Six blockers, all fixed above:

| Blocker | Fix |
|---|---|
| M1–M2 gave no English for CJK | M1 is the CLI end to end (§25) |
| Choosing the newest version by clock lost edits | ids, parents and explicit heads (§14.4) |
| The sidecar had no safe write path | JSONL, compare-and-swap, union merge (§14.6) |
| A settings file that might hold a key, named to get past Dan's `.env` hooks | `vid2sub.toml` refusing keys (§5) |
| A UI-set URL plus a key env var name could send any secret anywhere | endpoints fixed at launch; keys only to their origin (§6.4) |
| No authentication, and hostile text rendered on the app's origin | launch token; CSP; plain text (§6.1, §6.3) |

Corrections to the draft: Qwen3-ASR takes a vocabulary context; its aligner works in 180 s
pieces; whisper.cpp's `verbose_json` words are tokens; DTW needs flash attention off; `yue` isn't
a Plex/Jellyfin code; `qwen-asr` can't be an extra; Spark revisions aren't reported yet; the
Spark's translation default is Gemma 4, not the coder.

## 28. Decision log

| Date | Decision | By |
|---|---|---|
| 2026-10-14 | A local app now; the Pages UI driving a local engine ("B") later, designed for now | Dan |
| 2026-10-14 | Pages: a working editor with no install, plus a demo clip | Dan |
| 2026-10-14 | Input by path (typed or browsed), never a browser upload | Dan |
| 2026-10-14 | YouTube: audio only by default, "keep video" option | Dan |
| 2026-10-14 | Subtitles next to the video, Plex/Jellyfin names | Dan |
| 2026-10-14 | chatlas for LLM calls; transcription through the openai SDK or in-process engines | Dan |
| 2026-10-14 | Transcription on the Spark or locally, with timestamps fit for subtitles | Dan |
| 2026-10-14 | Player, transcript and editing in the app, Pages and local | Dan |
| 2026-10-14 | Unplayable video: audio straight away, preview copy on demand | Dan |
| 2026-10-14 | A sidecar next to the video | Dan |
| 2026-10-14 | A queue, one job at a time, skip existing | Dan |
| 2026-10-14 | Audio track auto-picked by language, overridable | Dan |
| 2026-10-14 | SRT always, ASS optional | Dan |
| 2026-10-14 | Settings in a file, UI changes per session, Copy settings | Dan |
| 2026-10-14 | CI builds the frontend into wheels; no PyPI; README covers a from-scratch build | Dan |
| 2026-10-14 | Core library with a CLI and the app on top | Dan |
| 2026-10-14 | vid2sub is a Python CLI application in its own right, installable as a uv tool or editable from a clone, for batch work in the terminal | Dan |
| 2026-10-14 | `vid2sub` with no arguments prints help; `vid2sub serve` starts the web app | Claude |
| 2026-10-14 | Languages: Mandarin, Cantonese, Japanese, English in; mainly English out; many models | Dan |
| 2026-10-14 | Detect the language from samples, suggest a model, user overrides | Dan |
| 2026-10-14 | NYC blue and orange, from `recordings`' brand | Dan |
| 2026-10-14 | Shinyreact's own skills for building the UI | Dan |
| 2026-10-14 | A council review before the spec | Dan |
| 2026-10-14 | `vid2sub.toml`, refusing key values; keys only from the environment | Dan, after the council |
| 2026-10-14 | A key may be typed in the UI, only for endpoints declared at launch | Dan, after the council |
| 2026-10-14 | Milestones re-phased so CJK → English works in M1 | Dan, after the council |
| 2026-10-14 | Importing an existing SRT/ASS as a track is in v1 | Dan, after the council |
| 2026-10-14 | v1 engines: endpoint, `mlx-qwen3-asr`, `faster-whisper`; `qwen-asr` not an extra | Claude (council); Dan didn't object |
| 2026-10-14 | Silero v6 ONNX for VAD | Claude (council); Dan didn't object |
| 2026-10-14 | Cantonese files named `.zh-HK`; `yue` only in the sidecar | Claude (council); Dan didn't object |
| 2026-10-14 | The install index is generated by `pages.yml` | Claude (council); Dan didn't object |
| 2026-10-14 | Gemma 4 as the Spark's translation default | Claude (council) |
| 2026-10-14 | No embedded YouTube player in v1 (CSP: no third-party requests); "keep video" instead | Claude (council); open for Dan |
| 2026-10-14 | Intel Macs unsupported (no onnxruntime wheel) | Claude (council); open for Dan |

## 29. Verify during the build

Each is checked in the milestone that first depends on it; the result goes into this spec.

- **M1:** Plex's handling of `zh-CN`, `zh-TW`, `zh-HK` (its support page couldn't be fetched);
  the Qwen3-ForcedAligner's output format (punctuation, units) and `mlx-qwen3-asr serve`'s
  stability; the real cue-timing quality of whisper.cpp tokens without DTW, against a
  hand-corrected episode; whether ffmpeg ≥6.0 is the right floor.

  **M1 results so far (2026-10-15, during the build; and Phase 2's Task 1, 2026-10-30 to
  2026-11-02).** The items marked *pending* need Dan's episodes, Plex and Jellyfin (the M1 plan's
  Task 36 exit test, run as Phase 2's first task: Dan, 2026-10-23, [Q&A item
  7](2026-10-14-vid2sub-qa.md)); those still owed are on Phase 2's Phase-end list ([Q&A item
  44](2026-10-14-vid2sub-qa.md)).

  - *ffmpeg.* Built and tested against ffmpeg 9.0.2 (Homebrew). An MKV made with
    `-itsoffset 2.0` reports the audio stream's `start_time` as 2.000 and the video's as 0.000,
    so vid2sub's timeline offset (§8.5) comes out at 2000 ms with no special handling. ffmpeg ≥6
    already refuses to probe HLS under a non-standard extension ("Not detecting m3u8/hls with
    non standard extension"); vid2sub's `-format_whitelist` also refuses a local `.m3u8`
    ("Format not on whitelist"). `-fflags +bitexact` alone makes chunk FLAC bytes reproducible.
    Whether 6.0 itself is the right floor: *pending* (CI's Ubuntu 24.04 runs ffmpeg 6.1).
  - *whisper.cpp on the Spark* (behind llama-swap, through local-ai's tunnel). The opt-in live
    test (`tests/test_live_spark.py`) passes: `verbose_json` parses into ordered, timed words.
    Requests without `language` return `language_probabilities`, so detection works through the
    Spark. An end-to-end `vid2sub run` on the 14 s public-domain fixture (detect → transcribe
    → translate to Japanese with Gemma 4 → SRT and ASS) took 22 s. Cue timing without DTW
    against a hand-corrected episode: *pending* (Phase 2's Task 23, which needs the editor).
  - *Gemma 4 structured output.* The live test passes: with thinking off through
    `chat_template_kwargs`, Gemma answers the per-batch JSON schema with the batch's own ids.
    Japanese targets at 4 characters per second (§12) condense heavily: a 2 s cue allows about
    8 characters ("to be here on this occasion" became "この日を迎え"). Revisit the Japanese
    reading speed against real episodes.
  - *Qwen3-ASR and its forced aligner on the Mac* (mlx-qwen3-asr's Session API, in-process).
    On the same fixture it returned 36 word units, the last ending at 13.84 s. vid2sub attaches
    the text's punctuation to the units either way, so whether the units carry punctuation
    doesn't change the output. Speed: *pending*; timings taken while the machine was heavily
    loaded (load average 15–37) ranged from 76 to 330 s per call, so re-time on an idle Mac.
    `mlx-qwen3-asr serve` isn't used in M1 (vid2sub runs it in-process). On 2026-11-02 a
    45.6-minute episode took 3 h 35 min on Dan's 16 GiB Mac with its swap nearly full, almost all
    of it paging (2,538 s system, 53 s user): no measure of Qwen3-ASR's speed. Dan's Mac is busy
    with agents around the clock, so long runs belong on the Spark (local-ai issue #35).
  - *Plex and Jellyfin file codes* (`zh-CN`, `zh-TW`, `zh-HK`, `ja`, `en`): Jellyfin shows `en`
    as English (2026-11-02); the rest, and Plex: *pending*.
  - *YouTube*: deno 2.9.8 is now installed (`vid2sub doctor`, 2026-10-30), with yt-dlp
    2026.10.26; vid2sub passes `--js-runtimes deno:<path>`, documented in yt-dlp 2026.08.19:
    *pending* a real download.
  - *A real episode, end to end* (2026-11-02): a 45.6-minute Mandarin drama episode, in place of
    a Cantonese one, through `mac-qwen` and the Spark's Qwen3.6 (Gemma wasn't loaded), checked on
    Dan's TV: "not bad", but some English cues were "giant blocks" (19 over 84 characters, up to
    218), some were held across silences (up to 31 s), and lines were missing (the detector found
    16.5 of 45.6 minutes as speech). These became Phase 2's Tasks 26 and 27 (Q&A items 36–41).
    A model the Spark couldn't fit beside another answered `no_fit`, which vid2sub waited on for
    about ten minutes.
- **M2:** the CSP that Shiny and shinyreact need (inline styles, `eval`); the 2026 browser codec
  matrix (Chrome HEVC depends on hardware; Firefox MKV arrived in late 2025). *Result (2026-10-24,
  Chromium via Playwright 1.64.1):* Shiny 1.8.0's one inline script, its busy indicators, is served
  as a file instead (`server.BUSY_INDICATORS`), so `script-src 'self'` holds with no violation; no
  `style-src` is needed and none is set; `eval` is never needed. Radix's modal parts and Select
  inject `<style>` elements, so the editor's modal parts use the native `<dialog>`, its menus are
  non-modal and its choices native `<select>`s.
- **M3:** CUDA cuBLAS setup for faster-whisper on Windows.
- **M4:** Pyodide and Shinylive versions at build time; Safari's File System Access status.
- **local-ai:** Qwen3-ASR under vLLM or torch on the GB10 (aarch64, sm_121). *Answered (Phase 2,
  Task 20, from local-ai's speech-service design on its `phase-2a`):* torch 2.13.0+cu130 runs the
  original Qwen3-ASR 1.7B and its forced aligner on the GB10 in bfloat16, through
  `qwen-asr-dgxspark` 0.1.1, as a service started by hand; vLLM serves the text but no words.
  vid2sub's contract tests (`tests/test_speech_service.py`) read its answer.
