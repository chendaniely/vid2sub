"""The Jobs page in Chromium (spec §17, §19.2, §19.3; S36, S37; the plan's Decision 7): paths
typed into a box become jobs; per-stage and per-chunk progress ("transcribing 1/2") is shown and
announced politely; Cancel takes a queued job out, and stops the running one between chunks,
after the chunk the server is transcribing; a finished job opens in the editor. Against
`vid2sub serve --demo` (its canned engine, on its own clip only) and against a vid2sub.toml whose
transcription endpoint is a fake whisper.cpp server that holds a chunk until the test lets it
go. Run with `make e2e`."""

import shutil
import subprocess
import threading

import pytest
from fakes import FakeServer
from helpers import SPEECH, make_clip
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e

WORDS = {"language": "english", "language_probabilities": {"en": 0.99},
         "segments": [{"text": " We meet at a college.", "start": 0.0, "end": 2.0,
                       "words": [{"word": " We", "start": 0.0, "end": 0.5, "probability": 0.9},
                                 {"word": " meet", "start": 0.5, "end": 1.0,
                                  "probability": 0.9},
                                 {"word": " at", "start": 1.0, "end": 1.2, "probability": 0.9},
                                 {"word": " a", "start": 1.2, "end": 1.4, "probability": 0.9},
                                 {"word": " college.", "start": 1.4, "end": 2.0,
                                  "probability": 0.9}]}]}


def open_jobs(page):
    page.get_by_test_id("nav-jobs").click()
    expect(page.get_by_test_id("jobs-page")).to_be_visible()


def start(page, *paths) -> None:
    page.get_by_test_id("jobs-paths").fill("\n".join(str(p) for p in paths))
    page.get_by_test_id("jobs-start").click()


def test_a_demo_job_runs_to_done_and_opens_in_the_editor_and_another_video_is_refused(
        page, server, tmp_path):
    copy = next(server.tmp.glob("vid2sub-demo-*/demo"))
    open_jobs(page)
    expect(page.get_by_test_id("main")).to_be_hidden()  # the editor stays mounted, out of sight
    expect(page.get_by_text("No jobs yet.")).to_be_visible()
    start(page, copy / "jfk.mp4", tmp_path / "mine.mkv")
    # The polite live region speaks in the editor too (S37), and names how the batch ended
    page.get_by_test_id("nav-editor").click()
    expect(page.get_by_test_id("jobs-page")).to_have_count(0)
    expect(page.get_by_test_id("main")).to_be_visible()
    expect(page.get_by_test_id("jobs-announce")).to_have_text(
        "jfk.mp4: done: the subtitles were up to date; "
        "mine.mkv: failed: the demo runs only its own clip", timeout=30_000)
    open_jobs(page)
    jobs = page.get_by_test_id("job")
    expect(jobs).to_have_count(2)
    expect(jobs.first).to_have_attribute("data-state", "done", timeout=30_000)
    expect(jobs.first.get_by_test_id("job-line")).to_have_text(
        "done: the subtitles were up to date")
    expect(jobs.nth(1)).to_have_attribute("data-state", "failed")
    expect(jobs.nth(1).get_by_test_id("job-line")).to_have_text(
        "failed: the demo runs only its own clip")
    expect(jobs.nth(1).get_by_test_id("job-hint")).to_have_text(
        "→ run vid2sub serve without --demo for your own videos")
    expect(page.get_by_test_id("jobs-announce")).not_to_have_text("")
    jobs.first.get_by_test_id("job-open").click()
    expect(page.get_by_test_id("editor")).to_be_visible()
    expect(page.get_by_test_id("cue-row")).to_have_count(4)


def long_clip(folder):
    """About 3 minutes 16 seconds of speech: two chunks of a 180-second engine (spec §8.7)."""
    folder.mkdir(parents=True, exist_ok=True)
    looped = folder / "looped.wav"
    subprocess.run([shutil.which("ffmpeg"), "-nostdin", "-v", "error", "-y", "-stream_loop",
                    "13", "-i", str(SPEECH), "-t", "196", "-c:a", "pcm_s16le", str(looped)],
                   check=True)
    return make_clip(folder, "Long talk.mkv", seconds=196, speech=looped, audio_langs=("eng",))


TOML = """
[endpoints.spark]
base_url = "{url}"

[models.spark-qwen]
catalog = "qwen3-asr-1.7b"
endpoint = "spark"
model = "qwen"
parser = "whisper.cpp"
local = true
auto = true
"""


def test_progress_is_shown_per_chunk_and_cancel_stops_between_chunks(launch, open_page,
                                                                       tmp_path):
    held = threading.Event()  # set once the first chunk arrives
    go = threading.Event()  # the test lets the first chunk's answer go

    def whisper(req):
        if req.path.endswith("/models"):
            return 200, {"object": "list", "data": [{"id": "qwen", "object": "model"}]}, {}
        name = req.form()["file"][0]
        if name == "chunk-0000.flac":
            held.set()
            assert go.wait(60)
        return 200, WORDS, {}

    clip = long_clip(tmp_path / "videos")
    short = make_clip(tmp_path / "videos", "Short.mkv", seconds=4)
    with FakeServer(responder=whisper) as spark:
        server = launch(tmp_path / "server", toml=TOML.format(url=spark.url))
        watched = open_page(server)
        page = watched.page
        open_jobs(page)
        start(page, clip, short)
        jobs = page.get_by_test_id("job")
        expect(jobs).to_have_count(2)
        expect(jobs.first.get_by_test_id("job-line")).to_have_text("transcribing 1/2",
                                                                   timeout=60_000)
        assert held.wait(30)
        expect(page.get_by_test_id("jobs-announce")).to_have_text("Long talk.mkv: transcribing 1/2")
        expect(jobs.first.locator("progress")).to_have_attribute("max", "2")
        # A queued job is taken out at once; the running one stops after this chunk (Decision 7)
        expect(jobs.nth(1).get_by_test_id("job-line")).to_have_text("waiting")
        jobs.nth(1).get_by_test_id("job-cancel").click()
        expect(jobs.nth(1)).to_have_attribute("data-state", "cancelled")
        jobs.first.get_by_test_id("job-cancel").click()
        expect(jobs.first.get_by_test_id("job-cancel")).to_have_text("Stopping…")
        expect(jobs.first).to_have_attribute("data-stopping", "true")  # the engine has it
        expect(jobs.first).to_have_attribute("data-state", "running")
        go.set()
        expect(jobs.first).to_have_attribute("data-state", "cancelled", timeout=30_000)
        uploads = [r.form()["file"][0] for r in spark.requests if r.path.endswith("/transcriptions")]
    assert "chunk-0000.flac" in uploads and "chunk-0001.flac" not in uploads
    assert not clip.with_name("Long talk.vid2sub.jsonl").exists()  # nothing half-made recorded
    assert watched.errors == [] and watched.violations() == []
