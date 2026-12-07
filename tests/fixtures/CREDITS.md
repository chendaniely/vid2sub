# Test fixtures

| File | Source | License |
|---|---|---|
| `speech/jfk-14s.wav` | 14 s from 0:30 of "JFK at Rice University", https://commons.wikimedia.org/wiki/File:Jfk_rice_university_we_choose_to_go_to_the_moon.ogg (via `recordings`' demo), 16 kHz mono | Public domain (John F. Kennedy Presidential Library & Museum) |
| `hostile/hostile.srt`, `hostile/hostile.ass`, `hostile/names.json` | written for these tests: markup, ASS overrides, a bidi override and path-like names that must show as plain text (spec §6.3, S26) | MIT |
| `speech-service/documented-shape.en.json` | written by hand: the words of `speech/jfk-14s.wav` in the shape local-ai's speech service answers in, with made-up times (`speech-service/README.md`) | Public domain (the speech, as above) |
| `speech-service/jfk-14s.en.json` | local-ai's speech service's answer to `speech/jfk-14s.wav`, recorded 2026-12-07 (`speech-service/README.md`) | Public domain (the speech, as above) |
