# Tests

- `uv run pytest` (`make test`) runs everything except the live and browser tests: `addopts` in
  `pyproject.toml` deselects the `live` and `e2e` markers. Tests marked `media` need ffmpeg and
  ffprobe; they skip without them unless `VID2SUB_REQUIRE_FFMPEG=1` (`make check` and CI set it).
- `make check` runs the suite, again under `TZ=UTC`, the frontend's tests, ruff and the leak
  scan, as CI does. It runs no browser or live test; CI runs the browser tests in a job of their
  own.
- Live tests (`make live`, or `uv run pytest -m live`) use real models and networks, opt-in:
  - `VID2SUB_LIVE_MLX=1` on an Apple Silicon Mac with `uv sync --extra mac`: Qwen3-ASR on the
    speech fixture (downloads the model on first run).
  - `VID2SUB_LIVE_SPARK=1` with local-ai's `make tunnel` running and `SPARK_API_KEY` exported:
    the Spark's whisper.cpp and Gemma 4.
  - `VID2SUB_LIVE_SPEECH=1` with `make speech` running on the Spark (Qwen3.6 unloaded first) and
    local-ai's `make tunnel` started after pulling its `phase-2a`: local-ai's speech service,
    Qwen3-ASR 1.7B with its forced aligner, on the speech fixture (no key). A variable of its
    own, since the service is up only while Dan runs it (Q&A item 71).
  - YouTube: set VID2SUB_LIVE_YOUTUBE_URL to a short public-domain video's link (no URL is built in); the test downloads its audio.
- The frontend's tests (`make test-js`: `npm run typecheck`, then Vitest's `npm test`, in
  `frontend/`) cover its pure logic, in `frontend/src/**/*.test.ts`. `src/build.test.ts` also
  checks the built `www/ui.js`: it skips without one unless `CI` is set (GitHub Actions sets
  it), and compares the bundle's React with the venv's `shinyreact.js`, skipping without it
  unless `VID2SUB_REQUIRE_SHINYREACT=1` (`make test-js` sets it, as CI's e2e job does).
- Browser tests (`make e2e`, marked `e2e`) drive Playwright's Chromium against a real
  `vid2sub serve` (`tests/e2e/conftest.py`): the demo, or a `vid2sub.toml` whose endpoints are
  fake servers on this machine. Each test starts its own server on a free port, with its own
  `TMPDIR` and none of your `VID2SUB_` variables, and signs in through the launch link as a
  person's browser does. A test fails on any console error or CSP violation its page reports,
  unless it checks for them itself.
  `make e2e` builds the frontend and installs Chromium first (`uv run playwright install
  chromium`; on Linux, `uv run playwright install --with-deps chromium` adds the system
  packages, as CI does). The demo's video needs an ffmpeg built with libvpx and libopus:
  `ffmpeg -hide_banner -encoders | grep -E 'libvpx-vp9|libopus'` lists both. Each server's output
  is `server.log` in its test's temporary folder; CI sets `PYTEST_ADDOPTS=--basetemp=e2e-tmp`
  and keeps them when the job fails.
- Fixtures are synthetic or public domain (`tests/fixtures/CREDITS.md`).
