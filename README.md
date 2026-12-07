# vid2sub

Subtitles for videos and YouTube, made on your own machine. vid2sub extracts the audio,
transcribes it with timestamps in the video's language, translates it, and writes SRT (and
optionally ASS) next to the video, named the way Plex and Jellyfin expect. It runs models on
your computer, on a machine you run (such as a DGX Spark), or, only when you allow it for a run,
on OpenAI.

Status: Phase 1 (M1, the command line) is built; Phase 2 (M2, the web editor) is being planned.
Design: [`docs/superpowers/specs/2026-10-14-vid2sub-design.md`](docs/superpowers/specs/2026-10-14-vid2sub-design.md),
whose Outline and Scenarios say what is built. Diagrams:
[`docs/architecture.md`](docs/architecture.md). How it is built: [`AGENTS.md`](AGENTS.md).
Changes: [`CHANGELOG.md`](CHANGELOG.md).

## Install

You need [uv](https://docs.astral.sh/uv/), ffmpeg 6 or later, and, for YouTube, deno 2.3 or later.
Some Linux distributions ship an older ffmpeg (such as 4.x), so use a newer package or a static
build; `vid2sub doctor` tells you.

| | macOS (Apple Silicon, 14+) | Windows | Linux |
|---|---|---|---|
| uv | `brew install uv` | `winget install astral-sh.uv` | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| ffmpeg | `brew install ffmpeg` | `winget install Gyan.FFmpeg` | your package manager |
| deno | `brew install deno` | `winget install DenoLand.Deno` | `curl -fsSL https://deno.land/install.sh \| sh` |

Then install the CLI from a clone (release wheels arrive with M4). None of this needs Node:

```bash
git clone https://github.com/chendaniely/vid2sub && cd vid2sub
uv tool install --editable '.[mac]'   # on a Mac: Qwen3-ASR in-process
uv tool install --editable .          # elsewhere
vid2sub doctor
```

`--editable` follows your clone, so `git pull` updates it. To work inside the project's own
environment instead: `uv sync --extra mac` and `uv run vid2sub …`.

## Configure

`vid2sub config init` prints a starter `vid2sub.toml` and `vid2sub config path` says where
vid2sub looks for it. Save the starter there, then edit it.

On macOS and Linux:

```bash
mkdir -p "$(dirname "$(vid2sub config path)")"
vid2sub config init > "$(vid2sub config path)"
```

On Windows (PowerShell), create the folder and save the starter the same way:

```powershell
$path = vid2sub config path
New-Item -ItemType Directory -Force (Split-Path $path) | Out-Null
vid2sub config init | Out-File -Encoding utf8 $path
```

`vid2sub.toml` names endpoints and models; it never holds a key, only the *names* of the
environment variables that do. Put keys in your shell's environment (on macOS and Linux, a file
your shell sources; on Windows, `setx NAME value` and a new terminal).

- **The DGX Spark:** start local-ai's tunnel (`make tunnel`, see local-ai's
  `website/how-to/pi.md`) and export `SPARK_API_KEY`. The starter config points at
  `http://127.0.0.1:9100/v1`. In a `vid2sub.toml` made before 2026-11-10, add
  `request_extra = { max_context = 0 }` under `[models.spark-turbo]`: without it the Spark's
  Whisper can repeat one line over and over on long dialogue.
  In one made before 2026-11-13, add the `[models.spark-large-v3]` block from the starter file
  too: the Spark loads Whisper large-v3 on demand, and vid2sub tries it first for Mandarin,
  Japanese and Korean there, and for Cantonese (weak).
- **OpenAI:** export `OPENAI_API_KEY`. Cloud models are used only on runs with `--allow-cloud`.
- **LM Studio or Ollama** (for translation): add an endpoint with its OpenAI-compatible URL.

## Use

```bash
vid2sub run "Show - S01E02.mkv" --to en              # detect the language, transcribe, translate
vid2sub run ~/TV/Show/Season\ 1 --from yue --to en   # a whole season, Cantonese
vid2sub run ~/TV/Show --recursive --skip-existing     # carry on where a run stopped
vid2sub run https://youtu.be/VIDEO_ID --to none       # captions in the video's own language
vid2sub detect ~/TV/Show/Season\ 1                    # detect each file's language, nothing else
vid2sub import fansub.srt --video ep1.mkv --lang ja   # use an existing SRT as the source
vid2sub translate ep1.mkv --to zh-Hant --stale-only   # translate only what changed
vid2sub write ep1.mkv --format ass                    # add ASS files from the sidecar
vid2sub models                                        # what can run on this machine now
```

Add `--dry-run` to `run` to see what would happen without writing anything.

With no `--from`, vid2sub detects each file's language with the first model that can: the Spark's
Whisper, else the Mac's Qwen3-ASR (the Spark's models come first, Dan's decision of 2026-11-13).
Whisper can't tell Mandarin from Cantonese, so a Chinese file it hears is marked uncertain and
skipped by default. For a folder in one Chinese language, pass `--from zh` (or `--from yue`), on a
Mac as on the Spark; or pass `--on-uncertain proceed` to carry on with the guess.

A `vid2sub.glossary.toml` in a show's folder helps with names (in translation everywhere, and in
transcription except on the Spark's Whisper, which ignores the prompt):

```toml
description = "Detective Conan, a Japanese anime"
[terms]
"工藤新一" = "Shinichi Kudo"
```

Files written next to `Show - S01E02.mkv`: `Show - S01E02.ja.srt`, `Show - S01E02.en.srt`
(Cantonese is `.zh-HK`, Mandarin `.zh-CN` or `.zh-TW`), and `Show - S01E02.vid2sub.jsonl`, the
sidecar that keeps every version. vid2sub never overwrites a subtitle file it didn't write.

Exit codes: 0 done; 1 an input failed (including a missing tool during `run`); 64 usage;
69 `vid2sub doctor` found an essential tool missing; 75 interrupted or a connection dropped
(run the same command with `--skip-existing`); 78 a settings problem.

### On the Spark, over a folder

vid2sub also runs on the DGX Spark itself (Linux, aarch64), over a mounted folder of videos, with
no tunnel:

1. Install as in *Install*: uv, then ffmpeg 6 or later from your package manager, then
   `uv tool install --editable .` from a clone. `vid2sub doctor` checks them.
2. Save the starter config as in *Configure*. Its `spark` endpoint already points at the front on
   loopback, `http://127.0.0.1:9100/v1`, so nothing else changes.
3. Export `SPARK_API_KEY` where a non-interactive shell reads it (a service or a cron job doesn't
   source your interactive shell's startup files). `vid2sub config path` and `vid2sub models` show
   what vid2sub sees.
4. Run a batch over the mounted folder, and rerun the same command to carry on after a stop. For
   a folder in one Chinese language, say which with `--from zh` or `--from yue`, as the note
   under *Use* explains:

```bash
vid2sub run --recursive --skip-existing --from zh <folder>   # Mandarin; `--from yue` for Cantonese
vid2sub run --recursive --skip-existing <folder>             # other languages: detected
```

The Spark's models come first, for transcription and for detecting the language: Mandarin goes to
Whisper large-v3, then turbo, and the Mac's Qwen3-ASR only when the Spark answers but serves
neither. When the Spark doesn't answer, vid2sub waits for it, up to `--wait-on-connection` (10
minutes by default), then stops with exit 75; rerun the same command to carry on, or pick another
model with `--model` (`vid2sub models` lists them). It also waits out the front's refusals (a
model loading, `no_fit`, a restart or a deploy) for as long as the front says, within that same
limit. Cantonese is weak on the Spark's Whisper. vid2sub reaches the Spark's Qwen3-ASR (below)
only from a Mac for now; on the Spark itself, it will once local-ai puts its speech service behind
the front (its Stage 2).

### Qwen3-ASR on the Spark, by hand

For Cantonese and Mandarin with word timings, local-ai runs Qwen3-ASR and its forced aligner as a
speech service of its own, up only while `make speech` runs on the Spark, with no key (local-ai's
`website/how-to/speech-by-hand.md`, on its `phase-2a` branch). From a Mac, vid2sub reaches it
through `make tunnel`, started after pulling `phase-2a`: a tunnel started before has no forward to
it. It isn't in the starter config; add it to yours, as that how-to has it:

```toml
[endpoints.spark-speech]
base_url = "http://127.0.0.1:58991/v1"

[models.spark-qwen]
catalog = "qwen3-asr-1.7b"
endpoint = "spark-speech"
model = "qwen3-asr-1.7b"
parser = "openai"
local = true
```

vid2sub uses `spark-qwen` only on a run that names it, so a configured entry whose service isn't
running never holds up another run. Named while the service is down, it is waited for, up to
`--wait-on-connection`, and then the run stops with exit 75, as for the rest of the Spark. Give it
the spoken language too: left to choose, the service heard no speech in most samples of a drama.

```bash
vid2sub run "Episode.mkv" --model spark-qwen --from yue --to en   # --from zh for Mandarin
```

Don't trust its captions on TV drama yet: on the one episode local-ai tried, 12 of 32 chunks
looped. Once its long episodes come back usable, `auto = true` under `[models.spark-qwen]` lets
vid2sub choose it by itself, first for Cantonese and Mandarin. Once set, routing and detection
pick it first, so while the service is down a run without `--from` (and any run whose route
starts with it) waits, then stops. Set it only once long episodes are usable, and keep the entry
out of your config when the service won't be up.

## Models

<!-- models:start -->
| Model | Task | Good for | Weak spots | Runs on |
|---|---|---|---|---|
| Qwen3-ASR 1.7B + ForcedAligner 0.6B | transcribe | Mandarin and Cantonese by a wide margin (Qwen's numbers: WenetSpeech-Yue long 8.85 vs Whisper large-v3's 46.64); strong English; Hong Kong and Guangdong accents; vocabulary context | Japanese is supported but has no published benchmark | Mac (mlx-qwen3-asr); the Spark from a Mac (local-ai's speech service) |
| Qwen3-ASR 0.6B + ForcedAligner 0.6B | transcribe | the same languages as the 1.7B, lighter and faster | less accurate than the 1.7B | Mac (mlx-qwen3-asr) |
| Whisper large-v3 | transcribe | Mandarin and Japanese on the Spark (until compared with Qwen3-ASR), 99 languages, vocabulary prompt (not on the Spark's whisper.cpp under max_context = 0) | slower than turbo; poor on Cantonese | the Spark (loads on demand); Windows/Linux (faster-whisper, M3) |
| Whisper large-v3-turbo | transcribe | English → English captions, quick drafts | weaker on Cantonese and tonal languages; no translate task | the Spark (always loaded); Windows/Linux from M3 |
| OpenAI whisper-1 | transcribe | a cloud fallback in any language | 25 MB per request (vid2sub's chunks fit); the audio leaves your machine | OpenAI |
| Gemma 4 26B-A4B | translate | Japanese → English, general translation; loads on demand on the Spark since local-ai's 44l (2026-11-12), so a run may wait for its load | — | the Spark |
| Qwen3.8 27B | translate | Mandarin and Cantonese → English | on the Spark it's Dan's coder: loads on demand, one slot, 41 GiB | the Spark |
| A local chat model | translate | translation on your own machine (LM Studio, Ollama, vLLM) | quality depends on the model you load | your machine |
| OpenAI GPT | translate | a cloud fallback for translation | the text leaves your machine | OpenAI |
<!-- models:end -->

Upgrade yt-dlp when YouTube changes: `uv tool upgrade vid2sub --upgrade-package yt-dlp`.

## Develop

```bash
make help     # list the targets
make setup    # uv sync --group dev
make test     # pytest (media tests need ffmpeg)
make check    # everything CI checks: the suite, again under UTC, lint, the leak scan
make lint
make live     # opt-in tests against real models; see tests/README.md
make readme   # refresh the model table above from the catalog
```
