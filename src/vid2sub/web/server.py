"""The Shiny server for the React frontend: every output is JSON from a pure view function, and
every message goes through shinyreact's `send_message` (spec §19.1).

As recordings' shiny_app.py does (packages/ui/src/recordings_ui/shiny_app.py at 8deb039): the
server holds only reactive computation and returns JSON (the shinyreact-build-app skill), and
`ReactApp(...)` is called in this file. It reads the launch's parts from `runtime.current()`,
which `vid2sub serve` sets before importing this module. An unset input is a silent exception the
client treats as pending; an explicit null clears a pane (§19.1). Work that blocks (the endpoint
check, opening, saving and retranslating) runs off the event loop, through `runtime.blocking`
only. The server runs in Pages too (spec §3.3, §21), so this module imports,
at its top, only the pure packages, shiny, shinyreact, htmltools, pydantic and
`vid2sub.web.{episode, views, runtime, ops}`, and reaches local-only work through the configured
`Runtime` (Task 14 round 14a; `tests/test_pages_imports.py`). Shiny's reconnect
stays off: nothing here calls `session.allow_reconnect`, so a tab whose engine restarted asks for
the new link instead of retrying (Review Focus 5).

The editor (spec §20): each tab holds at most one open episode, in an `Editor`. Every call that
changes it (open, edits, undo, redo, Save and picks) runs one at a time, in the order the tab
sent them, in a task of the tab's own that holds no reactive lock while it waits on the disk or
ffmpeg, so a slow open never freezes another tab and no edit is lost to a Save running at the
same time. The backend returns a new frozen `Episode` each time, which the editor sets as the
reactive value the `episode` output reads. The player gets the video by a media token, or the
playback audio when the browser can't play the video's audio (Decision 2) or, as the page
reports from canPlayType and the video's own errors, the video itself (`playback`, spec §8.2,
§8.8); its tokens are revoked with the episode when the tab opens another or closes: the mount
passes no lifespan events on, so that happens in `session.on_ended`. Requests come from the
browser, so they are checked before use and never echoed (§6.3, §6.8). Edits go through the
backend's `apply`, so the rules exist once (§20): an edit is checked at the door by
`ops.parse_op`, and it, undo and redo run on the event loop (about 0.02 s for 2,000 cues, Task
6); a request naming an episode the tab has since moved on from (sent before an open finished)
is dropped. Each edit, undo and redo is answered with `applied`, so the tab's crash draft keeps
only what was done and a Restore knows which steps were refused (Decision 31). Save (§14.5) and
a pick of a conflicted track's version (§14.4) block on the disk, so they run through
`runtime.blocking`; edits sent meanwhile wait their turn and land on the saved episode. Each
sends `save_result`: what was written, what was left alone, which tracks are in conflict, and
the notes. Two tabs, or a tab and a CLI run, saving one episode end in a conflict the later Save
sees (Review Focus 4, S32). Retranslate (§13.4, §20; S30) names source cues, or none for every
stale one; it waits on the model's server, so it too runs through `runtime.blocking`, with
`busy` at "retranslating" from the start (with no model named, the route's servers are asked
first) and `progress` after each batch, handed back to the loop from the worker thread. It is
reached through the runtime, whose `retranslate` turns the engine's errors into the pure
`RetranslateError`, so nothing here imports them. Cloud models only when the request itself says
`allow_cloud: true` (§7.2): the editor's box, unticked every time.

The settings drawer (§19.2, S35) is `web.settings`'s: the `settings` output (null in Pages, which
has no endpoints), a typed key (`typed_key`, read in the flush of its own message and replaced by
the page's null straight after, so Shiny's input map doesn't keep it; it lives only in the
engine's `KeyRing`), the session's defaults (`session_defaults`), and Test (`endpoint_test`, its
answer the `endpoint_test_result` message), which asks the endpoint's `/v1/models` through the
runtime, off the loop. A change any tab makes reaches every tab, through the session's listeners.

The Jobs page (§17, §19.2; S36) is the engine's queue, shown to every tab (`jobs`, from
`views.jobs_view`): full paths typed in (`jobs_submit`) become jobs, which the runtime's
`job_runner` runs through the pipeline one at a time; `job_cancel` takes a queued job out or
asks the running one to stop before its next chunk or batch (Decision 7). The queue tells its
listeners on the worker thread, so each tab's hands the change to its own loop.

The page is shinyreact's `page_react` (`www/ui.js` and `ui.css`), with `www/` also served at "/"
for the fonts, as ReactApp's own discovery mounts it. Its one change: Shiny 1.8.0 switches its busy
indicators on with an inline script, which the CSP's `script-src 'self'` blocks (§6.3), so the
same two lines are served as a file instead (checked in Chromium, spec §29). With that, the page
runs no inline script or style, and the CSP needs no `style-src` of its own.
"""

from __future__ import annotations

import asyncio
import contextvars
import itertools
import logging
import os
import re
from collections import deque
from pathlib import Path
from typing import Any, Literal

import shiny
import shinyreact
from htmltools import HTMLDependency
from shiny import Inputs, Outputs, Session, reactive
from shinyreact import ReactApp, page_react, reactive_output

from vid2sub.subs.edit import EditError
from vid2sub.subs.glossary import GlossaryError
from vid2sub.web import WWW, ops, runtime, views
from vid2sub.web.episode import Episode, OpenError, RetranslateError, SaveError, SaveResult
from vid2sub.web.settings import (
    NO_ENDPOINT,
    BadSetting,
    EndpointError,
    change_defaults,
    enter_key,
    models_shown,
    settings_view,
)

# By name: a test may load this file as a module of another name.
log = logging.getLogger("vid2sub.web.server")

STATUS_EVERY = 60  # seconds between checks of the local endpoints
MAX_PATH = 4096  # characters in a typed path
TYPE_A_PATH = "type the video's full path to open it"
FORMATS = (["srt"], ["srt", "ass"])  # exactly these two, as the page sends them
BAD_FORMATS = "Save writes srt, and ass when asked for: nothing was saved"
RENDITION = re.compile(r"r_[0-9a-f]{16}")  # sidecar.make_rendition's ids (spec §14.2)
CUE_ID = re.compile(r"c[0-9a-f]{8}")  # model.new_cue_id's ids, as ops.CueId checks them
MAX_IDS = 10_000  # source cues one retranslation may name: every cue of a long episode
PICK_CUES = "pick the cues to retranslate"
JOB_ID = re.compile(r"j[0-9a-f]{8}")  # jobs.Queue's ids
MAX_JOBS = 500  # paths one Start may queue
TYPE_PATHS = "type each video's full path, one per line: nothing was queued"
FINISHED = "that job had already finished"
STOPPING = "vid2sub is stopping: nothing was queued"
# htmltools keeps the highest version of a dependency per name. Shiny's own version with a local
# label (1.8.0+vid2sub, which PEP 440 sorts above 1.8.0) makes this one replace Shiny's
# shiny-busy-indicators: its stylesheet, without the inline script in its head. The second
# dependency is that script, as a file. tests/test_web_server.py checks the rendered page, so a
# Shiny or htmltools upgrade that stops this winning fails there.
BUSY_INDICATORS = [
    HTMLDependency(
        "shiny-busy-indicators",
        f"{shiny.__version__}+vid2sub",
        source={"package": "shiny", "subdir": "www/shared/busy-indicators"},
        stylesheet={"href": "busy-indicators.css"},
        all_files=True,
    ),
    HTMLDependency(
        "vid2sub-busy-indicators",
        "1",
        source={"subdir": str(Path(__file__).parent / "static" / "busy")},
        script={"src": "busy-indicators.js"},
    ),
]


def page() -> Any:
    """The page, rendered once, when this module is imported. A per-request render makes htmltools
    create and remove a throwaway directory on every GET (`package_dir`), and spec §6.2 says no GET
    writes anything. The cost: a rebuilt `ui.js` (its mtime is the dependency's version) needs a
    restart, and until then it is served at the old URL, so a browser may keep its cached copy."""
    return page_react(*BUSY_INDICATORS, src_dir=WWW, title="vid2sub")


def as_json(value: object) -> object:
    """An input's value as JSON has it: Shiny 1.8.0 reads every JSON array in a message as a tuple
    (`shiny._utils.lists_to_tuples`), and `ops.parse_op` takes JSON's lists, strictly."""
    if isinstance(value, dict):
        return {k: as_json(v) for k, v in value.items()}
    if isinstance(value, tuple):
        return [as_json(v) for v in value]
    return value


async def notice(session: Session, kind: Literal["info", "error"], text: str) -> None:
    """Tell the person something, as plain text (the frontend never renders it as markup)."""
    await shinyreact.send_message(session, "notice", {"kind": kind, "text": text})


class Editor:
    """One tab's episode. `submit` queues a request; one task per tab runs them in order, each to
    the end before the next, and publishes the episode the backend returned."""

    def __init__(self, rt: runtime.Runtime, session: Session):
        self.rt = rt
        self.session = session
        self.ep: Episode | None = None  # the truth; only the worker changes it
        self.media = runtime.Media(None, None)
        self.shown: reactive.Value[tuple[Episode, runtime.Media] | None] = reactive.value(None)
        self.busy: reactive.Value[str | None] = reactive.value(None)
        self.progress: reactive.Value[dict[str, int] | None] = reactive.value(None)
        self._retranslating: object | None = None  # the running retranslation's token
        self._todo: deque[tuple[str, object]] = deque()
        self._worker: asyncio.Task | None = None
        self._ended = False

    def submit(self, kind: str, request: object) -> None:
        if self._ended:
            return
        self._todo.append((kind, as_json(request)))
        if self._worker is None or self._worker.done():
            self._worker = asyncio.create_task(self._drain())

    async def end(self) -> None:
        """The tab closed: drop what waits, and close the episode once the running call ends."""
        self._ended = True
        self._todo.clear()
        if self.ep is not None:  # at once: a request still running can take an hour (S-2)
            self.rt.media.revoke_owner(self.ep.id)
        if self._worker is None or self._worker.done():
            self._close(self.ep)

    async def _drain(self) -> None:
        while self._todo and not self._ended:
            kind, request = self._todo.popleft()
            try:
                await getattr(self, f"_{kind}")(request)
            except Exception as err:  # noqa: BLE001 - one failing must not stop the queue
                # The type only: a message or traceback can carry a path (spec §6.8).
                log.error("the editor's %s failed: %s", kind, type(err).__name__)
                await notice(self.session, "error", f"something went wrong ({kind}); see the log")
                await self._set_busy(None)
        if self._ended:
            self._close(self.ep)

    async def _open(self, request: object) -> None:
        path = request.get("path") if isinstance(request, dict) else None
        if not isinstance(path, str) or not path.strip() or len(path) > MAX_PATH:
            await notice(self.session, "error", TYPE_A_PATH)
            return
        await self._set_busy("opening")
        try:
            ep = await runtime.blocking(self.rt.backend.open, path)
        except OpenError as err:
            await self._set_busy(None)
            await notice(self.session, "error", str(err))
            return
        old, self.ep = self.ep, ep
        if old is not None:
            self._close(old)
        self.media = runtime.Media(None, None)  # none of the old episode's, whatever happens next
        if ep.playable_audio:  # the video's token is made at once
            self.media = await runtime.blocking(self.rt.media_for, ep)
        else:
            # The playback audio can take minutes to make (§8.8): show the episode now, saying
            # so, and publish again when it is ready (Review Focus 3).
            await self._publish(busy="playback")
            self.media = await runtime.blocking(self.rt.media_for, ep)
        await self._publish(busy=None)
        if self.media.problem:
            await notice(self.session, "error", self.media.problem)

    async def _edit(self, request: object) -> None:
        ep = self._named(request)
        if ep is None or not isinstance(request, dict):
            return
        try:
            new = self.rt.backend.apply(ep, ops.parse_op(request.get("op")))
        except (ops.BadOp, EditError, OpenError) as err:  # each is fit to show, and echoes nothing
            await notice(self.session, "error", str(err))
            await self._applied(request, ep, ok=False, changed=False)
            return
        await self._show(new)
        await self._applied(request, ep, ok=True, changed=new is not ep)

    async def _undo(self, request: object) -> None:
        ep = self._named(request)
        if ep is not None:
            new = self.rt.backend.undo(ep)
            await self._show(new)
            await self._applied(request, ep, ok=True, changed=new is not ep)

    async def _redo(self, request: object) -> None:
        ep = self._named(request)
        if ep is not None:
            new = self.rt.backend.redo(ep)
            await self._show(new)
            await self._applied(request, ep, ok=True, changed=new is not ep)

    async def _applied(self, request: object, ep: Episode, *, ok: bool, changed: bool) -> None:
        """The `applied` message: whether the tab's edit, undo or redo `n` was made, and whether
        it changed the episode (an edit that changes nothing, or an undo with nothing to undo,
        pushes no undo step), so its crash draft keeps only the steps that moved the undo history
        and a Restore knows which steps didn't take (Decision 31; Task 17). `n` is the page's own
        count, sent back only when it is an integer."""
        n = request.get("n") if isinstance(request, dict) else None
        if isinstance(n, int) and not isinstance(n, bool):
            await shinyreact.send_message(self.session, "applied",
                                          {"episode": ep.id, "n": n, "ok": ok, "changed": changed})

    async def _save(self, request: object) -> None:
        ep = self._named(request)
        if ep is None or not isinstance(request, dict):
            return
        formats = request.get("formats")
        if not isinstance(formats, list) or formats not in FORMATS:
            await notice(self.session, "error", BAD_FORMATS)
            return
        await self._set_busy("saving")
        try:
            saved, result = await runtime.blocking(self.rt.backend.save, ep, formats=formats)
        except (SaveError, OpenError) as err:
            await self._set_busy(None)
            await notice(self.session, "error", str(err))
            return
        self.ep = saved
        await self._publish(busy=None)
        await self._report("save", saved, result)

    async def _resolve(self, request: object) -> None:
        ep = self._named(request)
        if ep is None or not isinstance(request, dict):
            return
        track, rendition = request.get("track"), request.get("rendition")
        if not (isinstance(track, str) and isinstance(rendition, str)
                and RENDITION.fullmatch(rendition)):
            await notice(self.session, "error", "pick one of the track's versions")
            return
        await self._set_busy("picking")
        try:
            picked, result = await runtime.blocking(self.rt.backend.resolve, ep, track, rendition)
        except (SaveError, OpenError) as err:  # never echoes the track or the rendition
            await self._set_busy(None)
            await notice(self.session, "error", str(err))
            return
        self.ep = picked
        await self._publish(busy=None)
        await self._report("pick", picked, result)

    async def _retranslate(self, request: object) -> None:
        """Retranslate (spec §13.4, §20): the source cues the request names, else (`ids` null)
        every stale or untranslated one. It blocks on the model's server, for minutes on a whole
        episode, so it runs through `runtime.blocking`, and each batch's progress hops back to
        this loop from the thread it runs on. Edits sent meanwhile wait their turn in this tab's
        queue and land on the retranslated episode. `allow_cloud` is the request's own, true or
        false, never a setting (§7.2). Whatever happens, `retranslate_result` says whether it ran,
        how many translation cues changed (added, replaced or dropped) and how many were added
        (none: it only dropped), so the tab's draft
        keeps only what changed the episode and a failed "Retranslate stale" is never taken for
        one with nothing stale."""
        ep = self._named(request)
        if ep is None or not isinstance(request, dict):
            return
        ok, changed, added = False, 0, 0
        try:
            track, ids = request.get("track"), request.get("ids")
            allow_cloud = request.get("allow_cloud")
            if not (isinstance(track, str) and isinstance(allow_cloud, bool) and _cue_ids(ids)):
                await notice(self.session, "error", PICK_CUES)
                return
            loop = asyncio.get_running_loop()
            job = self._retranslating = object()

            def on_batch(done: int, of: int) -> None:  # on the thread `blocking` runs it on
                asyncio.run_coroutine_threadsafe(self._progress(job, done, of), loop)

            await self._set_busy("retranslating")
            try:
                new = await runtime.blocking(self.rt.retranslate, ep, track, ids=ids,
                                             allow_cloud=allow_cloud, on_batch=on_batch)
            except (EditError, OpenError, GlossaryError) as err:  # fit to show, echoing nothing
                await self._set_busy(None)
                await notice(self.session, "error", str(err))
                return
            except RetranslateError as err:
                await self._set_busy(None)
                await notice(self.session, "error", f"couldn't retranslate: {err}"
                             + (f" → {err.hint}" if err.hint else ""))
                return
            finally:
                self._retranslating = None
            before = {c.id for c in ep.tracks.translations.get(track, ())}
            after = {c.id for c in new.tracks.translations.get(track, ())}
            added = len(after - before)  # none: a drop alone (Task 7 round 7a, I2), said so
            changed = max(added, len(before - after))
            self.ep = new
            await self._publish(busy=None)
            ok = True
        finally:
            n = request.get("n")
            await shinyreact.send_message(self.session, "retranslate_result", {
                "episode": ep.id, "n": n if type(n) is int else None, "ok": ok,
                "changed": changed, "added": added})

    async def _progress(self, job: object, done: int, of: int) -> None:
        """A batch finished (`on_batch`): shown while that retranslation still runs, so a late
        one never shows after it ended."""
        if self._retranslating is not job:
            return
        async with reactive.lock():
            self.progress.set({"done": done, "of": of})
            await reactive.flush()

    async def _report(self, kind: Literal["save", "pick"], ep: Episode,
                      result: SaveResult) -> None:
        """The `save_result` message: file names and track keys only, never a path (§6.8)."""
        await shinyreact.send_message(self.session, "save_result", {
            "episode": ep.id, "kind": kind, "written": list(result.written),
            "foreign": list(result.foreign), "conflicts": list(result.conflicts),
            "notes": list(result.notes)})

    async def _show(self, ep: Episode) -> None:
        if ep is not self.ep:  # the backend returns `ep` itself when nothing changed
            self.ep = ep
            await self._publish(busy=None)

    async def _playback(self, request: object) -> None:
        """The page found the browser can't play the video (spec §8.2: canPlayType, or the
        <video>'s error), so the video's token goes and the playback audio plays (§8.8)."""
        ep = self._named(request)
        if ep is None or self.media.video_url is None:  # nothing open, or the audio already
            return
        await self._set_busy("playback")
        self.rt.media.revoke_owner(ep.id)
        self.media = await runtime.blocking(self.rt.media_for, ep, audio_only=True)
        await self._publish(busy=None)
        if self.media.problem:
            await notice(self.session, "error", self.media.problem)

    def _named(self, request: object) -> Episode | None:
        """The open episode, when the request names it."""
        if (isinstance(request, dict) and self.ep is not None
                and request.get("episode") == self.ep.id):
            return self.ep
        return None

    def _close(self, ep: Episode | None) -> None:
        if ep is not None:
            self.rt.backend.close(ep.id)
            self.rt.media.revoke_owner(ep.id)

    async def _publish(self, *, busy: str | None) -> None:
        """Shows the episode as it is now: the reactive values change under Shiny's lock, and the
        flush sends the outputs, as an extended task's result does."""
        async with reactive.lock():
            self.shown.set(None if self.ep is None else (self.ep, self.media))
            self.busy.set(busy)
            self.progress.set(None)
            await reactive.flush()

    async def _set_busy(self, busy: str | None) -> None:
        async with reactive.lock():
            self.busy.set(busy)
            self.progress.set(None)
            await reactive.flush()


def _full_paths(paths: object) -> bool:
    """1 to MAX_JOBS fully qualified paths, each one line of at most MAX_PATH characters (spec
    §6.5: a typed path is fully qualified; the server's folder means nothing to the person)."""
    return (isinstance(paths, list) and 0 < len(paths) <= MAX_JOBS
            and all(isinstance(p, str) and 0 < len(p) <= MAX_PATH
                    and not any(ch in p for ch in "\r\n\0")
                    and os.path.isabs(os.path.expanduser(p)) for p in paths))


def _cue_ids(ids: object) -> bool:
    """None (every stale or untranslated cue), or 1 to MAX_IDS cue ids of new_cue_id's shape."""
    return ids is None or (isinstance(ids, list) and 0 < len(ids) <= MAX_IDS
                           and all(isinstance(i, str) and CUE_ID.fullmatch(i) for i in ids))


def server(input: Inputs, output: Outputs, session: Session) -> None:
    rt = runtime.current()

    @reactive_output
    def capabilities():
        return views.capabilities_view(rt.backend.capabilities())

    # The endpoint check runs as this session's extended task, off the event loop and outside
    # Shiny's reactive lock, now and every STATUS_EVERY seconds. The status keeps showing the last
    # result while the next check runs.
    found = reactive.value({})

    @reactive.extended_task
    async def check() -> dict[str, bool]:
        return await runtime.blocking(rt.reachable)

    @reactive.effect
    def _check_every_minute() -> None:
        reactive.invalidate_later(STATUS_EVERY)
        check.invoke()

    @reactive.effect
    def _keep_the_last_check() -> None:
        if check.status() == "success":
            found.set(check.result())

    # The settings drawer (spec §19.2, §5.3, §5.4; S35), the local engine's alone: the Pages
    # editor has no endpoints (`generate` is false there), so it is offered none of this. The
    # session's settings are the launch's, shared by every tab: a change any tab makes (a default,
    # a typed key) reaches every tab's views through the session's listeners.
    local = rt.backend.capabilities().generate
    ticks = itertools.count(1)
    changed = reactive.value(0)
    session.on_ended(rt.session.on_change(lambda: changed.set(next(ticks))))

    @reactive_output
    def status():
        changed()  # a typed key makes a key present
        return views.status_view(rt.config, rt.keys, found(),
                                 ffmpeg=bool(rt.backend.tools.ffmpeg))

    @reactive_output
    def settings():
        changed()
        if not local:
            return None
        return settings_view(rt.config, rt.keys, rt.session.defaults())

    @reactive.effect
    @reactive.event(input.typed_key)
    async def _typed_key() -> None:
        # Read in the flush of the message that brought it; the page sends null straight after,
        # which replaces it in this session's inputs and in the page's own copies (spec §5.3).
        request = as_json(input.typed_key())
        if not local:
            return
        try:
            said = enter_key(rt.config, rt.keys, request)
        except BadSetting as err:  # never echoes the key or the endpoint sent
            await notice(session, "error", str(err))
            return
        rt.session.changed()
        await notice(session, "info", said)

    @reactive.effect
    @reactive.event(input.session_defaults)
    async def _session_defaults() -> None:
        if not local:
            return
        try:
            rt.session.set_defaults(change_defaults(rt.session.defaults(),
                                                    as_json(input.session_defaults())))
        except BadSetting as err:
            await notice(session, "error", str(err))

    # A Test asks the endpoint for its models off the event loop, in a task of its own, so a
    # slow server holds up nothing else; one at a time per endpoint.
    testing: dict[str, asyncio.Task] = {}

    @reactive.effect
    @reactive.event(input.endpoint_test)
    def _endpoint_test() -> None:
        request = as_json(input.endpoint_test())
        name = request.get("endpoint") if isinstance(request, dict) else None
        n = request.get("n") if isinstance(request, dict) else None
        if not isinstance(name, str) or name in testing:
            return
        testing[name] = asyncio.create_task(test_endpoint(name, n if type(n) is int else None))
        testing[name].add_done_callback(lambda _: testing.pop(name, None))

    async def test_endpoint(name: str, n: int | None) -> None:
        if not local or name not in rt.config.endpoints:
            await notice(session, "error", NO_ENDPOINT)  # never echoes the name sent
            return
        try:
            listed = await runtime.blocking(rt.endpoint_models, name)
        except EndpointError as err:
            result = {"ok": False, "models": [], "more": 0,
                      "error": str(err) + (f" → {err.hint}" if err.hint else "")}
        except Exception as err:  # noqa: BLE001 - one Test failing must not stop the session
            log.error("an endpoint test failed: %s", type(err).__name__)
            result = {"ok": False, "models": [], "more": 0,
                      "error": "something went wrong; see the log"}
        else:
            models, more = models_shown(listed)
            result = {"ok": True, "models": models, "more": more, "error": None}
        await shinyreact.send_message(session, "endpoint_test_result",
                                      {"endpoint": name, "n": n, **result})

    editor = Editor(rt, session)
    session.on_ended(editor.end)

    @reactive.effect
    @reactive.event(input.open)
    def _open() -> None:
        editor.submit("open", input.open())

    @reactive.effect
    @reactive.event(input.playback)
    def _playback() -> None:
        editor.submit("playback", input.playback())

    @reactive.effect
    @reactive.event(input.edit)
    def _edit() -> None:
        editor.submit("edit", input.edit())

    @reactive.effect
    @reactive.event(input.undo)
    def _undo() -> None:
        editor.submit("undo", input.undo())

    @reactive.effect
    @reactive.event(input.redo)
    def _redo() -> None:
        editor.submit("redo", input.redo())

    @reactive.effect
    @reactive.event(input.save)
    def _save() -> None:
        editor.submit("save", input.save())

    @reactive.effect
    @reactive.event(input.resolve)
    def _resolve() -> None:
        editor.submit("resolve", input.resolve())

    @reactive.effect
    @reactive.event(input.retranslate)
    def _retranslate() -> None:
        editor.submit("retranslate", input.retranslate())

    # The Jobs page (spec §17, §19.2; S36): the engine's queue, the same in every tab, and the
    # local engine's alone (Pages has no jobs: `generate` is false there). The queue's listeners
    # run on the thread that changed it, the worker's mostly, so each change is handed to this
    # session's loop, in its context, with one refresh waiting at most.
    jobs_changed = reactive.value(0)
    if local:
        loop = asyncio.get_running_loop()
        here = contextvars.copy_context()
        job_ticks = itertools.count(1)
        waiting = [False]

        async def refresh() -> None:
            waiting[0] = False
            async with reactive.lock():
                jobs_changed.set(next(job_ticks))
                await reactive.flush()

        def heard() -> None:  # on the worker thread, or this loop's
            if not waiting[0]:
                waiting[0] = True
                loop.call_soon_threadsafe(lambda: asyncio.ensure_future(refresh()),
                                          context=here)

        session.on_ended(rt.queue.on_change(heard))

    @reactive_output
    def jobs():
        jobs_changed()
        if not local:
            return None
        return views.jobs_view(rt.queue.jobs())

    @reactive.effect
    @reactive.event(input.jobs_submit)
    async def _jobs_submit() -> None:
        if not local:
            return
        request = as_json(input.jobs_submit())
        paths = request.get("paths") if isinstance(request, dict) else None
        if not _full_paths(paths):
            await notice(session, "error", TYPE_PATHS)  # never echoes what was typed
            return
        try:
            rt.queue.submit(paths)
        except RuntimeError:  # closed: the engine is stopping
            await notice(session, "error", STOPPING)

    @reactive.effect
    @reactive.event(input.job_cancel)
    async def _job_cancel() -> None:
        if not local:
            return
        request = as_json(input.job_cancel())
        job = request.get("job") if isinstance(request, dict) else None
        if not (isinstance(job, str) and JOB_ID.fullmatch(job) and rt.queue.cancel(job)):
            await notice(session, "info", FINISHED)

    @reactive_output
    def episode():
        shown = editor.shown()
        if shown is None:
            return None  # an explicit null: nothing is open
        ep, media = shown
        return views.episode_view(ep, video_url=media.video_url, audio_url=media.audio_url,
                                  default_formats=rt.session.defaults().formats)

    @reactive_output
    def busy():
        return editor.busy()

    @reactive_output
    def progress():
        return editor.progress()


# bookmark_store="disable" is Shiny's default, said here so that no session state is written to
# disk or put in a URL (tests/test_web_server.py checks it).
app = ReactApp(server, ui=page(), static_assets={"/": WWW}, bookmark_store="disable")
app.sanitize_errors = True  # an output's error text may hold a key or a path (spec §6.8)
