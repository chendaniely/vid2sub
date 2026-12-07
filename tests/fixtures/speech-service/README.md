# local-ai's speech service: its answers

`verbose_json` answers from local-ai's speech service (Qwen3-ASR 1.7B with its forced aligner, run
by hand on the Spark: local-ai's `website/design/speech-service.md`), read by vid2sub's OpenAI
parser, `parse_openai` (spec §9.2, §22.3). `tests/test_speech_service.py` runs its contract tests
over each file in its `ANSWERS` list. A file is named
`<clip>.<the language vid2sub should read from it>.json`.

## Written by hand

- `documented-shape.en.json` is not a recording. It is what the service's `answer_for`
  (`stack/speech/serve.py` on local-ai's `phase-2a`, `ff6906d`) makes of an English result:
  `language` as an ISO code; `text` with each run of whitespace made one space; `duration`; one
  segment, `id` 0, from the first word's start to the last word's end; and top-level `words` of
  `{"word", "start", "end"}` in seconds, each a literal span of the text from its unit's first
  letter or digit to its last, so a word carries its own punctuation: inside it (`3.5`), or a
  gap's, a spaced dash included (`dollars -`, `fit_the_gaps`). The words are the speech in
  `../speech/jfk-14s.wav`; the times are made up.

## Recorded from the service

On Dan's Mac, from the repo's root, with `make speech` running on the Spark (Qwen3.6 unloaded
first) and local-ai's `make tunnel` started after pulling its `phase-2a`. The service takes no
key, so none is sent. The clip is encoded as vid2sub encodes a chunk (16 kHz mono FLAC, no
metadata) and uploaded under vid2sub's upload name, with the fields vid2sub sends for a
`parser = "openai"` model:

```bash
curl -sS http://127.0.0.1:58991/v1/models
OUT="${TMPDIR:-/tmp}/vid2sub-speech" && mkdir -p "$OUT"
ffmpeg -nostdin -v error -i tests/fixtures/speech/jfk-14s.wav -ac 1 -ar 16000 \
  -map_metadata -1 -fflags +bitexact -c:a flac -y "$OUT/chunk-0000.flac"
curl -sS --fail-with-body --max-time 900 -o "$OUT/answer.json" -w 'HTTP %{http_code}\n' \
  -F "file=@$OUT/chunk-0000.flac;filename=chunk-0000.flac;type=audio/flac" \
  -F "model=qwen3-asr-1.7b" -F "language=en" -F "response_format=verbose_json" \
  -F "timestamp_granularities[]=word" -F "timestamp_granularities[]=segment" \
  http://127.0.0.1:58991/v1/audio/transcriptions \
  && uv run python -m json.tool --indent 2 --no-ensure-ascii "$OUT/answer.json" \
       tests/fixtures/speech-service/jfk-14s.en.json
```

The first `curl` prints `{"object":"list","data":[{"id":"qwen3-asr-1.7b"}]}`, the second
`HTTP 200`.

| File | Clip | Sent | Recorded |
|---|---|---|---|
| `jfk-14s.en.json` | `../speech/jfk-14s.wav` | `model=qwen3-asr-1.7b`, `language=en` | 2026-12-07 |
