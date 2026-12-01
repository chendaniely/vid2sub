"""The Jobs page's server (spec §17, §19.2, §19.3; S36): paths typed into a box become jobs on
the engine's queue, run by the pipeline with the session's targets and formats as each job
starts; every tab hears each job's stage and progress, handed from the worker thread to the
event loop; Cancel takes a queued job out or stops the running one between chunks; anything but
full paths is refused, echoing nothing; the demo runs only its own clip, with the canned engine
and translation; and the Pages editor has no jobs."""

import dataclasses
import json
import os
import threading
import time

import pytest
from starlette.testclient import TestClient
from test_web_server import (  # noqa: F401 - fresh_reactive_lock is autouse
    BASE,
    JSON,
    PAGE,
    PORT,
    TOKEN,
    Tab,
    fresh_reactive_lock,
    tab,
)
from test_web_settings import Browser

from vid2sub import jobs, pipeline
from vid2sub.cache import Cache
from vid2sub.config import Config
from vid2sub.engines.base import EngineError
from vid2sub.engines.clients import KeyRing
from vid2sub.jobs import JobView
from vid2sub.media.tools import Tools
from vid2sub.pipeline import Cancelled, InputResult, RunContext, RunOptions
from vid2sub.web import demo, runtime, server, views
from vid2sub.web.app import create_app
from vid2sub.web.settings import Defaults

# A path typed into the box is refused unless it is fully qualified on the system the test
# runs on (spec §6.5). On Windows "/films/a.mkv" has no drive, so these take the current one
# there, and stay "/films/…" elsewhere (Python 3.13 made Windows' os.path.isabs say so).
A_MKV = os.path.abspath(os.path.join(os.sep, "films", "a.mkv"))
B_MKV = os.path.abspath(os.path.join(os.sep, "films", "b.mkv"))
OUTPUTS = {"jobs"}


# ---- the view ----------------------------------------------------------------------------------


def test_the_jobs_view_names_each_job_by_its_file_with_its_stage_and_progress():
    done = InputResult(input="/films/Show - S01E01.mkv", status="done",
                       written=["Show - S01E01.en.srt"], notes=["used ja like the others"])
    failed = InputResult(input="/films/b.mkv", status="failed", reason="couldn't reach the server",
                         hint="is `make tunnel` running?", kind="connection")
    view = views.jobs_view([
        JobView("j00000001", "/films/Show - S01E01.mkv", "done", "translate", (2, 2), done),
        JobView("j00000002", "/films/b.mkv", "failed", "transcribe", (1, 3), failed,
                "is `make tunnel` running?"),
        JobView("j00000003", "/films/c.mkv", "running", "transcribe", (7, 11)),
        JobView("j00000004", "/films/d.mkv", "queued"),
    ])
    assert view == {"jobs": [
        {"id": "j00000001", "name": "Show - S01E01.mkv", "path": "/films/Show - S01E01.mkv",
         "state": "done", "stage": "translate", "progress": [2, 2], "status": "done",
         "reason": None, "hint": None, "written": ["Show - S01E01.en.srt"],
         "notes": ["used ja like the others"], "stopping": False, "waiting": None,
         "can_open": True},
        {"id": "j00000002", "name": "b.mkv", "path": "/films/b.mkv", "state": "failed",
         "stage": "transcribe", "progress": [1, 3], "status": "failed",
         "reason": "couldn't reach the server", "hint": "is `make tunnel` running?",
         "written": [], "notes": [], "stopping": False, "waiting": None,
         "can_open": False},
        {"id": "j00000003", "name": "c.mkv", "path": "/films/c.mkv", "state": "running",
         "stage": "transcribe", "progress": [7, 11], "status": None, "reason": None,
         "hint": None, "written": [], "notes": [], "stopping": False, "waiting": None,
         "can_open": False},
        {"id": "j00000004", "name": "d.mkv", "path": "/films/d.mkv", "state": "queued",
         "stage": None, "progress": None, "status": None, "reason": None, "hint": None,
         "written": [], "notes": [], "stopping": False, "waiting": None,
         "can_open": False}]}


def test_a_job_whose_language_was_unclear_says_so_and_cant_be_opened():
    unclear = InputResult(input="/films/a.mkv", status="uncertain",
                          reason="the language is unclear: ja or zh")
    (job,) = views.jobs_view([JobView("j00000001", "/films/a.mkv", "done", "detect", None,
                                      unclear)])["jobs"]
    assert job["status"] == "uncertain" and job["reason"] == unclear.reason
    assert job["can_open"] is False


# ---- the runner --------------------------------------------------------------------------------


def until(check, timeout=10.0):
    end = time.monotonic() + timeout
    while not check():
        assert time.monotonic() < end, "timed out waiting"
        time.sleep(0.01)


def test_the_runner_runs_the_pipeline_with_the_sessions_defaults_as_each_job_starts(
        tmp_path, monkeypatch):
    seen: list[tuple[list[str], list[str], bool]] = []
    gate = threading.Event()

    def run_one(source, ctx):
        seen.append((ctx.options.targets, ctx.options.formats, ctx.options.allow_cloud))
        ctx.events("stage", {"stage": "decode"})
        ctx.events("chunk", {"index": 1, "of": 2})
        if source.endswith("a.mkv"):
            assert gate.wait(10)
        return InputResult(input=source, status="done")

    monkeypatch.setattr(pipeline, "run_one", run_one)
    rt = runtime.build(Config.model_validate({"defaults": {"targets": ["ja"]}}),
                       tools=Tools(None, None, None), keys=KeyRing(environ={}),
                       cache=Cache(tmp_path / "cache", max_bytes=0))
    try:
        assert rt.job_context.options.allow_cloud is False  # nothing presets it (§7.2)
        rt.queue.submit(["/films/a.mkv", "/films/b.mkv"])
        until(lambda: rt.queue.jobs()[0].progress == (1, 2))
        rt.session.set_defaults(Defaults(("en", "ko"), ("srt", "ass")))  # while a.mkv runs
        gate.set()
        until(lambda: all(j.state == "done" for j in rt.queue.jobs()))
    finally:
        rt.queue.close()
    assert seen == [(["ja"], ["srt"], False), (["en", "ko"], ["srt", "ass"], False)]


def test_a_cancelled_job_stops_and_the_next_one_runs(tmp_path, monkeypatch):
    def run_one(source, ctx):
        while not ctx.cancelled():
            ctx.sleep(0.01)
        raise Cancelled()

    monkeypatch.setattr(pipeline, "run_one", run_one)
    rt = runtime.build(Config(), tools=Tools(None, None, None), keys=KeyRing(environ={}),
                       cache=Cache(tmp_path / "cache", max_bytes=0))
    try:
        first, _ = rt.queue.submit(["/films/a.mkv", "/films/b.mkv"])
        until(lambda: rt.queue.jobs()[0].state == "running")
        assert rt.queue.cancel(first)
        until(lambda: rt.queue.jobs()[0].state == "cancelled")
        until(lambda: rt.queue.jobs()[1].state == "running")
    finally:
        rt.queue.close()


def test_a_job_whose_server_never_answers_fails_with_its_reason_and_its_fix(
        tmp_path, monkeypatch):
    # Task 19's Spec review, I-1: Paused (the wait spent) once ended the job "failed: see the log".
    def run_one(source, ctx):
        def down():
            raise EngineError("connection", "couldn't reach the server",
                              hint="is it running? For the Spark: is `make tunnel` running?")

        return pipeline._retrying(down, ctx)

    monkeypatch.setattr(pipeline, "run_one", run_one)
    tools, keys = Tools(None, None, None), KeyRing(environ={})
    ctx = RunContext(config=Config(), tools=tools, keys=keys,
                     options=RunOptions(wait_on_connection_s=0))  # nothing to wait with
    rt = runtime.build(Config(), tools=tools, keys=keys, job_context=ctx,
                       cache=Cache(tmp_path / "cache", max_bytes=0))
    try:
        rt.queue.submit(["/films/a.mkv"])
        until(lambda: rt.queue.jobs()[0].state == "failed")
        (job,) = views.jobs_view(rt.queue.jobs())["jobs"]
    finally:
        rt.queue.close()
    assert job["status"] == "failed" and job["reason"] == "couldn't reach the server"
    assert "make tunnel" in job["hint"]


def test_cancel_ends_a_wait_for_the_server_at_once_and_sends_nothing_more(tmp_path,
                                                                           monkeypatch):
    # Task 19's Spec review, I-2: the wait was time.sleep, so Cancel waited out the whole delay.
    calls: list[int] = []

    def run_one(source, ctx):
        def refused():
            calls.append(1)
            raise EngineError("refused", "the Spark is loading a model", retry_after=20.0)

        return pipeline._retrying(refused, ctx)

    monkeypatch.setattr(pipeline, "run_one", run_one)
    rt = runtime.build(Config(), tools=Tools(None, None, None), keys=KeyRing(environ={}),
                       cache=Cache(tmp_path / "cache", max_bytes=0))
    try:
        (job,) = rt.queue.submit(["/films/a.mkv"])
        until(lambda: rt.queue.jobs()[0].waiting == "refused")
        began = time.monotonic()
        assert rt.queue.cancel(job)
        until(lambda: rt.queue.jobs()[0].state == "cancelled", timeout=3)
        assert time.monotonic() - began < 1
    finally:
        rt.queue.close()
    assert calls == [1]  # no second request was sent


@pytest.mark.media
def test_the_demo_runs_its_own_clip_with_the_canned_engine_and_refuses_anything_else(
        tmp_path):
    tools = Tools.find()
    copy = demo.prepare(tools)
    rt = demo.runtime_for(copy, tools)
    try:
        assert rt.session.defaults() == Defaults(("ja",), ("srt",))
        rt.queue.submit([str(copy / demo.VIDEO), str(tmp_path / "mine.mkv")])
        until(lambda: all(j.state in ("done", "failed") for j in rt.queue.jobs()), timeout=60)
        ran, refused = rt.queue.jobs()
    finally:
        rt.queue.close()
    assert ran.state == "done" and ran.result.status == "done", ran.result
    assert refused.state == "failed" and refused.result.reason == "the demo runs only its own clip"
    assert refused.hint == "run vid2sub serve without --demo for your own videos"


# ---- the server --------------------------------------------------------------------------------


class Gated:
    """A runner that reports a stage and two chunks, then waits for its source's gate,
    stopping if cancelled."""

    def __init__(self):
        self.gates: dict[str, threading.Event] = {}

    def gate(self, source: str) -> threading.Event:
        return self.gates.setdefault(source, threading.Event())

    def __call__(self, source, events, cancelled):
        events("stage", {"stage": "decode"})
        events("chunk", {"index": 1, "of": 2})
        while not self.gate(source).wait(0.01):
            if cancelled():
                raise Cancelled()
        return InputResult(input=source, status="done", written=["a.en.srt"])


@pytest.fixture
def gated():
    return Gated()


@pytest.fixture
def rt(tmp_path, gated):
    made = runtime.build(Config(), tools=Tools(None, None, None), keys=KeyRing(environ={}),
                         cache=Cache(tmp_path / "cache", max_bytes=0))
    made.queue.close()
    made = dataclasses.replace(made, queue=jobs.Queue(gated))
    runtime.configure(made)
    yield made
    for gate in list(gated.gates.values()):
        gate.set()
    runtime.configure(None)
    made.queue.close()


def client_for(rt):
    c = TestClient(create_app(rt, token=TOKEN, port=PORT, shiny_app=server.app), base_url=BASE)
    c.__enter__()
    assert c.post("/auth", content=json.dumps({"token": TOKEN}),
                  headers={**JSON, **PAGE}).status_code == 204
    return c


@pytest.fixture
def client(rt):
    c = client_for(rt)
    yield c
    c.__exit__(None, None, None)


def listed(t: Tab) -> list[dict]:
    return t.value("jobs")["jobs"] if t.has("jobs") and t.value("jobs") else []


def test_paths_typed_into_the_box_become_jobs_whose_progress_reaches_every_tab(
        client, rt, gated):
    with tab(client, OUTPUTS) as a, tab(client, OUTPUTS) as b:
        a.until(lambda t: t.has("jobs"))
        assert a.value("jobs") == {"jobs": []}
        a.set(jobs_submit={"n": 1, "paths": [A_MKV, "~/films/b.mkv"]})
        running = b.until(lambda t: listed(t) and listed(t)[0]["progress"] == [1, 2]
                          and listed(t))
        assert [(j["name"], j["state"]) for j in running] == [("a.mkv", "running"),
                                                              ("b.mkv", "queued")]
        assert running[0]["stage"] == "transcribe"
        a.set(job_cancel={"n": 2, "job": running[1]["id"]})  # queued: taken out
        a.until(lambda t: listed(t)[1]["state"] == "cancelled")
        gated.gate(A_MKV).set()
        finished = b.until(lambda t: listed(t)[0]["state"] == "done" and listed(t))
        assert finished[0]["written"] == ["a.en.srt"] and finished[0]["can_open"] is True
        assert finished[1]["state"] == "cancelled"
        a.set(job_cancel={"n": 3, "job": running[0]["id"]})  # finished: nothing to cancel
        a.until(lambda t: t.notices())
        assert [n["text"] for n in a.notices()] == ["that job had already finished"]


def test_cancelling_the_running_job_stops_it_and_the_next_one_starts(client, rt, gated):
    with tab(client, OUTPUTS) as t:
        t.until(lambda t: t.has("jobs"))
        t.set(jobs_submit={"n": 1, "paths": [A_MKV, B_MKV]})
        first = t.until(lambda t: listed(t) and listed(t)[0]["state"] == "running"
                        and listed(t)[0])
        assert first["stopping"] is False
        t.set(job_cancel={"n": 2, "job": first["id"]})
        t.until(lambda t: [j["state"] for j in listed(t)] == ["cancelled", "running"])
        assert listed(t)[0]["stopping"] is False  # stopped: no longer stopping


def test_anything_but_full_paths_is_refused_whole_and_echoes_nothing(client, rt):
    with tab(client, OUTPUTS) as t:
        t.until(lambda t: t.has("jobs"))
        for n, paths in enumerate([["films/a.mkv"], ["https://youtu.be/abcdefghijk"], [""],
                                   "/films/a.mkv", ["/films/a.mkv", 7], [], ["/" + "a" * 5000],
                                   ["/films/<script>.mkv\n/films/b.mkv"]], 1):
            t.set(jobs_submit={"n": n, "paths": paths})
        t.set(job_cancel={"n": 9, "job": "<b>"})
        t.until(lambda t: len(t.notices()) == 9)
        assert [n["text"] for n in t.notices()] == [server.TYPE_PATHS] * 8 + [server.FINISHED]
        assert server.TYPE_PATHS == ("type each video's full path, one per line: nothing was "
                                     "queued")
        assert "<" not in json.dumps(t.notices()) and rt.queue.jobs() == []


def test_the_pages_editor_has_no_jobs(rt):
    pages = dataclasses.replace(rt, backend=Browser(rt.backend))
    runtime.configure(pages)
    c = client_for(pages)
    try:
        with tab(c, OUTPUTS) as t:
            t.until(lambda t: t.has("jobs"))
            assert t.value("jobs") is None
            t.set(jobs_submit={"n": 1, "paths": ["/films/a.mkv"]})
            t.set(job_cancel={"n": 2, "job": "j00000001"})
            t.set(open={"path": "/nowhere/x.mkv", "n": 3})  # something it does answer
            t.until(lambda t: t.notices())
    finally:
        c.__exit__(None, None, None)
    assert rt.queue.jobs() == []
