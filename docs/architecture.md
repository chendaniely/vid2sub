# vid2sub: architecture

Every diagram of vid2sub lives on this page; the spec
(`docs/superpowers/specs/2026-10-14-vid2sub-design.md`) and the other docs link here rather than
drawing their own copy. Built parts are solid; planned parts are dashed and labelled with the
phase that brings them.

## Three ways to run it

The CLI and the local web app call the same core; the Pages editor runs the pure subtitle code in
the browser and can't generate subtitles (spec §3.1).

```mermaid
flowchart LR
  subgraph user["User's machine"]
    term["Terminal<br/>vid2sub run · detect · translate"]
    browser["Browser<br/>React UI"]
    web["vid2sub serve<br/>FastAPI + Shiny on 127.0.0.1"]
    core["vid2sub core library<br/>media · engines · subs · translate"]
    tools["ffmpeg · ffprobe · yt-dlp + deno"]
    mlx["In-process engine<br/>mlx-qwen3-asr (Mac)"]
    fw["In-process engine<br/>faster-whisper<br/>(Phase 3)"]
    files[("Video folder<br/>video · .vid2sub.jsonl · .xx.srt")]
  end
  spark["DGX Spark: the front at 127.0.0.1:9100/v1<br/>(through make tunnel, or on the Spark itself)<br/>whisper.cpp · Gemma 4"]
  speech["DGX Spark: local-ai's speech service, by hand (make speech)<br/>127.0.0.1:58991/v1 through make tunnel, from a Mac<br/>Qwen3-ASR + forced aligner"]
  cloud["OpenAI<br/>models only with --allow-cloud"]
  pages["GitHub Pages<br/>Shinylive editor<br/>(Phase 4)"]
  term --> core
  browser -->|"websocket + token cookie"| web
  web --> core
  core --> tools
  core --> mlx
  core -.-> fw
  core <--> files
  core -->|"chunks, cue text; Test: its model list"| spark
  core -->|"chunks, for a run that names it"| speech
  core -->|"chunks, cue text (--allow-cloud); Test: its model list, on a click"| cloud
  pages -.->|"File System Access"| files
  classDef planned stroke-dasharray: 5 5
  class fw,pages planned
```

## The local web app

`vid2sub serve` makes one engine per launch, on `127.0.0.1` only (spec §19, Phase 2). Every
request, the websocket's handshake included, passes the three guards first (`web.guards`,
`web.auth`); the FastAPI shell's own routes win, and the Shiny app, mounted at `/` last, serves
the page and runs the editor and the Jobs page. With `--demo`, `web.demo.runtime_for` builds the
same parts around a `DemoBackend` that opens only its copy's episode, with a canned engine and
translation, and `isolate()`'s audit hook refuses any write outside the copy and any connection
beyond this machine.

```mermaid
flowchart LR
  browser["Browser<br/>React UI (www/ui.js)"]
  subgraph engine["vid2sub serve on 127.0.0.1 (web.app.create_app)"]
    host["HostGuard<br/>Host, and the websocket's Origin"]
    write["WriteGuard<br/>same-origin JSON writes only;<br/>the CSP on every response"]
    token["TokenGuard<br/>the launch cookie"]
    subgraph api["FastAPI shell"]
      auth["/auth<br/>launch token → HttpOnly cookie"]
      healthz["/healthz"]
      media["/media/{token}<br/>video or playback audio,<br/>never a path (MediaTokens)"]
      shiny["Shiny app at /<br/>web.server"]
    end
  end
  browser -->|"page, websocket, /media/"| host --> write --> token
  token --> auth & healthz & media & shiny
```

Inside the Shiny app is the Pages-safe line: `web.server` and `web.views` import, at their top,
only the pure packages, shiny, shinyreact, htmltools, pydantic and `web.episode`, `web.ops`,
`web.views`, `web.runtime` and `web.settings`, since Phase 4 runs them in Pyodide
(`tests/test_pages_imports.py` pins it). Everything local is made by `runtime.build()` and
reached through the launch's `Runtime`, and every call that blocks goes through
`runtime.blocking`: a worker thread here, inline in Pyodide. Each tab's `Editor` runs that
tab's requests one at a time, in order; the job queue is the engine's, shared by every tab.

```mermaid
flowchart TB
  subgraph pagesafe["Pages-safe"]
    server["web.server<br/>a session per tab: outputs, inputs, send_message"]
    editor["Editor, per tab<br/>open, edit, undo, redo, save,<br/>resolve, retranslate: in order"]
    views["web.views<br/>episode_view · jobs_view: plain JSON"]
    ops["web.ops.parse_op<br/>every edit checked at the door"]
    settings["web.settings<br/>settings_view · Session's defaults"]
    runtime["web.runtime<br/>Runtime · blocking"]
    pure["vid2sub.subs · parse · catalog · web.episode"]
  end
  subgraph local["Local only"]
    backend["web.backend.LocalBackend<br/>open · apply · save · resolve · retranslate"]
    queue["jobs.Queue<br/>one worker thread, one job at a time"]
    tokens["web.media.MediaTokens"]
    keys["engines.clients.KeyRing<br/>keys from the environment;<br/>typed keys, this launch only"]
  end
  core["vid2sub core<br/>store · translate · pipeline.run_one · media · engines"]
  files[("Video folder<br/>video · .vid2sub.jsonl · .xx.srt")]
  server --> editor
  server --> views
  server --> settings
  editor --> ops
  views --> pure
  editor -->|"rt.backend · runtime.blocking"| runtime
  server -->|"jobs_submit · job_cancel"| runtime
  runtime --> backend & queue & tokens & keys
  backend --> core
  queue -->|"runtime.job_runner"| core
  core <--> files
```
