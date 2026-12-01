import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { Editor, type Requests, type Saving } from "@/components/Editor";
import { JobsPage } from "@/components/JobsPage";
import { resultNotices } from "@/components/SaveBar";
import { type DefaultsChange, SettingsDrawer } from "@/components/SettingsDrawer";
import { TopBar } from "@/components/TopBar";
import { LOST_MESSAGES, type Lost, whyLost } from "@/lib/connection";
import { type DraftStep, type Offer, type Replay, addStep, clearDraft, draftKey, draftStorage, dropStep, followHeads, heard, loadDraft, moveDraft, offersFor, replayable, tabId, tabStorage, trimSaved } from "@/lib/draft";
import { randomHex, shownIds } from "@/lib/ids";
import { announcement, spoken } from "@/lib/jobs";
import { type Shown, addNotice, dismissNotice } from "@/lib/notices";
import { retranslateNotice } from "@/lib/retranslate";
import { pacer } from "@/lib/sends";
import { dropQueuedKeys, pageConnected } from "@/lib/shinyPage";
import { useSetShinyInput, useShinyInitialized, useShinyMessageHandler, useShinyOutputValue } from "@/sr";
import type { AppliedMessage, Busy, Capabilities, EditOp, EndpointTestResult, EpisodeView, JobItem, JobsView, Progress, RetranslateResultMessage, SaveResultMessage, SettingsView, Status } from "@/types";

type Ask = { episode: string; n: number };
type Step = { edit: EditOp } | { undo: true } | { redo: true };

type JQueryLike = (target: Document) => {
  on(event: string, handler: () => void): unknown;
  off(event: string, handler: () => void): unknown;
};

export default function App() {
  const initialized = useShinyInitialized();
  // Every output is subscribed here, and every message handler lives here: shinyreact 0.1.0
  // drops a message that has no handler, and an output that unmounts logs "Output <id> not found"
  // for each later value (recordings' App.tsx). A new output or message gets a line here too.
  const capabilities = useShinyOutputValue<Capabilities>("capabilities");
  const status = useShinyOutputValue<Status>("status");
  const episode = useShinyOutputValue<EpisodeView | null>("episode");
  const busy = useShinyOutputValue<Busy>("busy");
  const progress = useShinyOutputValue<Progress>("progress");
  const settings = useShinyOutputValue<SettingsView | null>("settings");
  const jobs = useShinyOutputValue<JobsView | null>("jobs");
  // Every input is set from here too. Each request carries a count, so the same path asked for
  // twice is still two requests. `debounceMs: 0` is still a trailing timer: two values set in one
  // task send only the last.
  const setOpen = useSetShinyInput<{ path: string; n: number } | null>("open", null, { priority: "event", debounceMs: 0 });
  const setPlayback = useSetShinyInput<{ episode: string; n: number } | null>("playback", null, { priority: "event", debounceMs: 0 });
  const setEdit = useSetShinyInput<(Ask & { op: EditOp }) | null>("edit", null, { priority: "event", debounceMs: 0 });
  const setUndo = useSetShinyInput<Ask | null>("undo", null, { priority: "event", debounceMs: 0 });
  const setRedo = useSetShinyInput<Ask | null>("redo", null, { priority: "event", debounceMs: 0 });
  const setSave = useSetShinyInput<(Ask & { formats: ("srt" | "ass")[] }) | null>("save", null, { priority: "event", debounceMs: 0 });
  const setResolve = useSetShinyInput<(Ask & { track: string; rendition: string }) | null>("resolve", null, { priority: "event", debounceMs: 0 });
  const setRetranslate = useSetShinyInput<(Ask & { track: string; ids: string[] | null; allow_cloud: boolean }) | null>("retranslate", null, { priority: "event", debounceMs: 0 });
  const setTypedKey = useSetShinyInput<{ endpoint: string; key: string; n: number } | null>("typed_key", null, { priority: "event", debounceMs: 0 });
  const setEndpointTest = useSetShinyInput<{ endpoint: string; n: number } | null>("endpoint_test", null, { priority: "event", debounceMs: 0 });
  const setDefaults = useSetShinyInput<(DefaultsChange & { n: number }) | null>("session_defaults", null, { priority: "event", debounceMs: 0 });
  const setJobsSubmit = useSetShinyInput<{ paths: string[]; n: number } | null>("jobs_submit", null, { priority: "event", debounceMs: 0 });
  const setJobCancel = useSetShinyInput<{ job: string; n: number } | null>("job_cancel", null, { priority: "event", debounceMs: 0 });
  const sent = useRef(0);
  // One request per task, in order: shinyreact's debounce keeps only the last value set in a task.
  const pace = useMemo(() => pacer(), []);

  // The crash-recovery draft (spec §14.5, S34; Decision 31): every edit, undo and redo is also
  // written to localStorage as sent, under the heads the episode was opened at and this tab's id,
  // and the server's word that it refused one takes it out again. Opening an episode offers every
  // tab's draft for its heads. Restoring one replays it through the server's rules and clears it
  // only once every step was done again; otherwise it is kept and the editor says how many steps
  // failed. This tab's own draft starts again then, or when the person edits or discards instead
  // of restoring. When a Save or a pick moves the heads, this tab's draft always goes with them;
  // a Save then takes out the steps it wrote (a pick writes none, and keeps the other tracks'
  // edits). A draft on offer is the exception: a Save that moves the heads clears it (it was made
  // on versions that are gone), a Save that changed nothing leaves it on offer (Q&A item 51). No
  // other tab's draft is ever touched by it.
  const tab = useMemo(() => tabId(tabStorage()), []);
  const [offers, setOffers] = useState<Offer[]>([]);
  const offering = useRef(false); // offers are up and this tab's old draft not yet dropped
  const drafted = useRef<{ id: string; key: string; heads: Record<string, string> } | null>(null);
  const replaying = useRef<Replay | null>(null);
  const saveSent = useRef<number | null>(null); // the count of the Save in flight
  const saveInFlight = useRef(false); // a Save was sent and its result is not yet acted on
  const saved = useRef(0); // the count of the last Save heard to have written (steps up to it are in a version)
  useEffect(() => {
    if (!episode) {
      drafted.current = null;
      return;
    }
    const key = draftKey(episode.heads, tab);
    const was = drafted.current;
    const store = draftStorage();
    if (was?.id === episode.id && was.key !== key) {
      // A Save or a pick moved the heads: this tab's draft goes with them, less what a Save has
      // written (a Save's own result trims it too, whichever arrives first), and what is on offer
      // is worked out again for the new heads (the Spec review's C-2, C-3).
      if (offering.current) {
        // A draft on offer is from an earlier page, whose request counts mean nothing here, so
        // no Save's count trims it. A Save that moved the heads under it clears it (it was made
        // on versions that are gone); a pick carries it.
        if (saveInFlight.current) clearDraft(store, was.key);
        else moveDraft(store, was.key, key);
      } else {
        followHeads(store, was.key, key, saved.current);
      }
      if (offering.current) {
        const found = offersFor(store, episode.heads);
        offering.current = found.length > 0;
        setOffers(found);
      }
    }
    if (was?.id !== episode.id) {
      const found = offersFor(store, episode.heads);
      offering.current = found.length > 0;
      setOffers(found);
    }
    drafted.current = { id: episode.id, key, heads: episode.heads };
  }, [episode, tab]);
  const dropOffers = useCallback(() => { // editing or discarding instead: this tab starts afresh
    if (!offering.current) return;
    offering.current = false;
    setOffers([]);
    if (drafted.current) clearDraft(draftStorage(), drafted.current.key);
  }, []);

  // A retranslation goes in the draft as a marker only (never replayed: a restored draft asks no
  // model), dropped when the server says it changed nothing; `asking` remembers which were
  // "Retranslate stale", for the notice.
  const asking = useRef(new Map<number, { track: string; stale: boolean }>());
  const episodeId = episode?.id ?? null;
  // The tracks with a retranslation sent whose result isn't back: from the click, not from when
  // `busy` arrives (the request may wait in the queue behind a Save or the playback audio). The
  // page opens no box on such a track and sends no second request (Task 17's Spec review, C-3,
  // I-1). Another episode opened ends them: its results are for the old one.
  const [pending, setPending] = useState<{ n: number; track: string }[]>([]);
  useEffect(() => {
    asking.current.clear();
    setPending([]);
  }, [episodeId]);
  const steps = useMemo(() => {
    const ask = (): Ask | null => (episodeId ? { episode: episodeId, n: ++sent.current } : null);
    // Sends one edit, undo or redo, and keeps it in the draft as sent; returns its request's count.
    return (step: Step): number | null => {
      const a = ask();
      if (!a) return null;
      if (drafted.current) addStep(draftStorage(), drafted.current.key, { ...step, n: a.n } as DraftStep);
      if ("edit" in step) pace(() => setEdit({ ...a, op: step.edit }));
      else if ("undo" in step) pace(() => setUndo(a));
      else pace(() => setRedo(a));
      return a.n;
    };
  }, [episodeId, pace, setEdit, setUndo, setRedo]);
  const requests = useMemo<Requests>(() => {
    const ask = (): Ask | null => (episodeId ? { episode: episodeId, n: ++sent.current } : null);
    const send = <T,>(set: (v: T) => void, value: T | null) => value && pace(() => set(value));
    return {
      edit: (op) => { dropOffers(); steps({ edit: op }); },
      undo: () => { dropOffers(); steps({ undo: true }); },
      redo: () => { dropOffers(); steps({ redo: true }); },
      save: (formats) => {
        const a = ask();
        if (a) {
          saveSent.current = a.n;
          saveInFlight.current = true;
        }
        send(setSave, a && { ...a, formats });
      },
      resolve: (track, rendition) => {
        saveInFlight.current = false; // a pick is not a Save's heads
        const a = ask();
        send(setResolve, a && { ...a, track, rendition });
      },
      retranslate: (track, ids, allowCloud) => {
        if (asking.current.size > 0) return; // one at a time: its buttons are disabled too
        const a = ask();
        if (!a) return;
        setPending((p) => [...p, { n: a.n, track }]);
        dropOffers();
        if (drafted.current) addStep(draftStorage(), drafted.current.key, { retranslate: true, n: a.n });
        asking.current.set(a.n, { track, stale: ids === null });
        send(setRetranslate, { ...a, track, ids, allow_cloud: allowCloud });
      },
    };
  }, [episodeId, pace, dropOffers, steps, setSave, setResolve, setRetranslate]);
  useShinyMessageHandler("retranslate_result", (data: RetranslateResultMessage) => {
    if (!episode || data.episode !== episode.id || data.n === null) return;
    const asked = asking.current.get(data.n);
    asking.current.delete(data.n);
    setPending((p) => p.filter((r) => r.n !== data.n));
    if (!(data.ok && data.changed > 0) && drafted.current) dropStep(draftStorage(), drafted.current.key, data.n);
    if (!asked) return;
    const label = episode.tracks.find((t) => t.key === asked.track)?.label ?? asked.track;
    const n = retranslateNotice(data, label, asked.stale);
    if (n) setNotices((shown) => addNotice(shown, n, nextId.current++));
  });

  useShinyMessageHandler("applied", (data: AppliedMessage) => {
    if (!episode || data.episode !== episode.id) return;
    // refused, or changed nothing (it pushed no undo step): either way it replays to nothing
    if (!(data.ok && data.changed) && drafted.current) dropStep(draftStorage(), drafted.current.key, data.n);
    const now = replaying.current && heard(replaying.current, data.n, data.ok && data.changed);
    if (!now) return;
    let { replay, end } = now;
    if (now.send) { // the next step, now that this one took
      const { n: _, ...asSent } = now.send;
      const n = steps(asSent as Step);
      if (n !== null) {
        replaying.current = { ...replay, waiting: n };
        return;
      }
      end = "stopped";
    }
    replaying.current = null;
    if (end === "clean") clearDraft(draftStorage(), replay.from);
    else {
      const rest = replay.total - replay.done;
      setNotices((shown) => addNotice(shown, { kind: "error", text: `${rest} restored ${rest === 1 ? "step" : "steps"} of ${replay.total} couldn't be replayed: the draft is kept. ${replay.done} ${replay.done === 1 ? "step was" : "steps were"} restored, and Restore stopped at the next because it no longer fits this episode.` }, nextId.current++));
    }
  });

  const [conflictsFound, setConflictsFound] = useState(0);
  const [savesHeard, setSavesHeard] = useState(0);
  const [typing, setTyping] = useState(false); // a box open whose text isn't committed (C-1)
  useShinyMessageHandler("save_result", (data: SaveResultMessage) => {
    if (!episode || data.episode !== episode.id) return;
    for (const n of resultNotices(data, episode.tracks, episode.video.name)) setNotices((shown) => addNotice(shown, n, nextId.current++));
    if (data.conflicts.length) setConflictsFound((k) => k + 1);
    const at = drafted.current;
    if (data.kind !== "save" || !at) return;
    // What this Save wrote is no longer unsaved: the steps up to its count leave the draft, and
    // the ones sent behind it stay. A draft on offer holds steps from an earlier page, not this
    // Save's: it is left alone here (the effect on the heads clears it if they moved).
    saved.current = Math.max(saved.current, saveSent.current ?? 0);
    if (!offering.current) trimSaved(draftStorage(), at.key, saved.current);
    setSavesHeard((k) => k + 1);
  });
  // Declared after the effect on the episode, so that once the episode this Save made has been
  // seen (it is published before the result is sent), the Save no longer counts as in flight.
  useEffect(() => {
    if (savesHeard > 0) saveInFlight.current = false;
  }, [savesHeard]);
  // the cues the opened episode has: what a restored draft's edits can name (C-2)
  const known = useMemo(() => (episode ? shownIds(episode.rows) : new Set<string>()), [episode]);
  const saving: Saving = {
    // the steps Restore would send, for each draft that has any
    drafts: offers.map((o) => ({ key: o.key, at: o.draft.at, steps: replayable(o.draft.steps, known).length })).filter((d) => d.steps > 0),
    conflictsFound,
    onTyping: setTyping,
    onRestore: (key) => {
      const at = drafted.current;
      const store = draftStorage();
      const draft = loadDraft(store, key);
      if (!at || !draft) return;
      offering.current = false;
      setOffers([]);
      let from = key;
      if (key === at.key) { // this tab's own (a reload): set aside until the server has redone it
        from = draftKey(at.heads, `t${randomHex(4)}`);
        moveDraft(store, key, from);
      } else {
        clearDraft(store, at.key);
      }
      // One step at a time: each is sent once the one before took (the `applied` handler)
      const [first, ...next] = replayable(draft.steps, known);
      const { n: _, ...asSent } = first ?? { n: 0 };
      const n = first ? steps(asSent as Step) : null;
      if (n !== null) replaying.current = { from, next, waiting: n, done: 0, total: next.length + 1 };
      else if (!first) clearDraft(store, from);
    },
    onDiscard: dropOffers,
  };

  // The settings drawer (spec §19.2, S35). A typed key is sent once, and null straight after, in
  // a task of its own: Shiny's input map on the server, its copy in the page, and shinyreact's
  // keep each input's last value, and the null replaces the key in all three (§5.3). It is never
  // kept anywhere else in the page: not in state, storage, the draft or a notice.
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [tests, setTests] = useState<Record<string, EndpointTestResult | "testing">>({});
  useShinyMessageHandler("endpoint_test_result", (r: EndpointTestResult) => {
    if (typeof r?.endpoint === "string") setTests((t) => ({ ...t, [r.endpoint]: r }));
  });
  const onTypedKey = (endpoint: string, key: string) => {
    const n = ++sent.current;
    // With no socket the key is dropped, not queued: shiny.js would hold it in $pendingMessages
    // for good (vid2sub never reconnects). A key set just before the socket closed reaches
    // $sendMsg a debounce (one timer) later, so once the paced null is set the queue is scrubbed
    // again, whenever the socket is gone.
    pace(() => { if (pageConnected()) setTypedKey({ endpoint, key, n }); });
    pace(() => {
      setTypedKey(null);
      for (const ms of [0, 50, 250]) setTimeout(() => { if (!pageConnected()) dropQueuedKeys(); }, ms);
    });
  };
  const onTest = (endpoint: string) => {
    setTests((t) => ({ ...t, [endpoint]: "testing" }));
    const n = ++sent.current;
    pace(() => setEndpointTest({ endpoint, n }));
  };
  const onDefaults = (change: DefaultsChange) => {
    const n = ++sent.current;
    pace(() => setDefaults({ ...change, n }));
  };

  // The Jobs page (spec §19.2, S36), where the engine makes subtitles (`generate`; Pages hides
  // it, §21). The editor stays mounted while it shows, so the player keeps its place.
  const [screen, setScreen] = useState<"editor" | "jobs">("editor");
  const generate = capabilities?.generate ?? false;
  // The one polite live region for job progress (spec §19.3, S37), here and not in JobsPage so it
  // speaks while the editor shows. It changes only when a job's state, stage, chunk, batch or
  // wait does, and names a job that ended in the same change as the next one's start.
  const [announced, setAnnounced] = useState("");
  const heardJobs = useRef<{ key: string; list: readonly JobItem[] | null }>({ key: "", list: null });
  const jobList = jobs?.jobs ?? null;
  useEffect(() => {
    if (!jobList) return;
    const key = spoken(jobList);
    if (key === heardJobs.current.key) return;
    setAnnounced(announcement(jobList, heardJobs.current.list));
    heardJobs.current = { key, list: jobList };
  }, [jobList]);
  const onSubmitJobs = (paths: string[]) => {
    const n = ++sent.current;
    pace(() => setJobsSubmit({ paths, n }));
  };
  const onCancelJob = (job: string) => {
    const n = ++sent.current;
    pace(() => setJobCancel({ job, n }));
  };
  const onOpenJob = (path: string) => {
    setOpen({ path, n: ++sent.current });
    setScreen("editor");
  };

  // Closing the tab with unsaved edits warns first (S34): listened for only while there are
  // some, as MDN advises; preventDefault, and returnValue for older browsers.
  const dirty = (episode?.dirty ?? false) || typing;
  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = true;
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  const [notices, setNotices] = useState<Shown[]>([]);
  const nextId = useRef(1);
  useShinyMessageHandler("notice", (data: unknown) => {
    // A refused Save sends no result, only a notice: it no longer moves the heads.
    if ((data as { kind?: unknown } | null)?.kind === "error") saveInFlight.current = false;
    setNotices((shown) => addNotice(shown, data, nextId.current++));
  });

  // The websocket closed: ask the engine once why, and say so; never reconnect (Review Focus 5).
  const [lost, setLost] = useState<Lost | null>(null);
  // Set the moment shiny.js says the socket closed, before `whyLost` has answered: the drawer
  // sends nothing in that gap, and what shiny.js queued meanwhile goes (I-2).
  const [disconnected, setDisconnected] = useState(false);
  const check = useCallback(() => {
    setDisconnected(true);
    dropQueuedKeys();
    void whyLost((input, init) => window.fetch(input, init)).then(setLost);
  }, []);
  useEffect(() => {
    // Shiny triggers shiny:disconnected through jQuery, which addEventListener never sees.
    const $ = (window as unknown as { jQuery?: JQueryLike }).jQuery;
    if (!$) return;
    $(document).on("shiny:disconnected", check);
    return () => void $(document).off("shiny:disconnected", check);
  }, [check]);

  if (!initialized && lost === null) return null; // no flash of empty defaults while connecting
  return (
    <div className="flex h-dvh flex-col" data-testid="app">
      <TopBar capabilities={capabilities} status={status} onSettings={capabilities?.generate ? () => setSettingsOpen(true) : undefined} />
      <SettingsDrawer open={settingsOpen && Boolean(settings)} onClose={() => setSettingsOpen(false)} connected={!disconnected && lost === null} settings={settings ?? null}
        tests={tests} onTest={onTest} onTypedKey={onTypedKey} onDefaults={onDefaults} />
      {lost && (
        // Above Shiny's grey disconnected overlay (z-index 99998), which ignores the pointer.
        <div role="alert" data-testid="lost" className="relative z-[99999] flex items-center gap-3 border-b border-destructive bg-card px-4 py-2 text-destructive">
          <span>{LOST_MESSAGES[lost]}</span>
          {lost === "stopped" && (
            <button type="button" className="underline" onClick={check} data-testid="check-again">Check again</button>
          )}
          {lost === "dropped" && (
            <button type="button" className="underline" onClick={() => window.location.reload()}>Reload</button>
          )}
        </div>
      )}
      {generate && (
        <nav aria-label="Screens" className="flex gap-1 border-b border-border bg-card px-4 text-sm">
          {(["editor", "jobs"] as const).map((s) => (
            <button key={s} type="button" aria-current={screen === s ? "page" : undefined} onClick={() => setScreen(s)}
              className={`border-b-2 px-2 py-1.5 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-ring ${screen === s ? "border-(--brand-orange) font-bold" : "border-transparent"}`} data-testid={`nav-${s}`}>
              {s === "editor" ? "Editor" : "Jobs"}
            </button>
          ))}
        </nav>
      )}
      {generate && <p role="status" aria-live="polite" className="sr-only" data-testid="jobs-announce">{announced}</p>}
      {generate && screen === "jobs" && (
        <section aria-label="Jobs" className="min-h-0 flex-1">
          <JobsPage jobs={jobs?.jobs ?? []} onSubmit={onSubmitJobs} onCancel={onCancelJob} onOpen={onOpenJob} />
        </section>
      )}
      <main className="min-h-0 flex-1" hidden={generate && screen === "jobs"} data-testid="main">
        <Editor
          episode={episode ?? null}
          busy={busy ?? null}
          progress={progress ?? null}
          retranslating={pending.map((p) => p.track)}
          pathInput={capabilities?.path_input ?? false}
          generate={generate}
          onOpen={(path) => setOpen({ path, n: ++sent.current })}
          onCantPlay={() => episode && setPlayback({ episode: episode.id, n: ++sent.current })}
          requests={requests}
          saving={saving}
        />
      </main>
      <section aria-label="Notices" className="fixed right-4 bottom-4 z-[99999] flex w-80 flex-col gap-2">
        <div role="status" aria-live="polite" className="flex flex-col gap-2">
          {notices.filter((n) => n.kind === "info").map((n) => <NoticeCard key={n.id} notice={n} onDismiss={setNotices} />)}
        </div>
        <div role="alert" className="flex flex-col gap-2">
          {notices.filter((n) => n.kind === "error").map((n) => <NoticeCard key={n.id} notice={n} onDismiss={setNotices} />)}
        </div>
      </section>
    </div>
  );
}

function NoticeCard({ notice, onDismiss }: { notice: Shown; onDismiss: (f: (s: Shown[]) => Shown[]) => void }) {
  return (
    <div className={`flex items-start gap-2 rounded-lg border bg-card p-3 text-sm shadow ${notice.kind === "error" ? "border-destructive text-destructive" : "border-border"}`} data-testid="notice">
      {/* Plain text: a notice can carry a file name or a server's error (spec §6.3). */}
      <span className="flex-1">{notice.text}</span>
      <button type="button" aria-label="Dismiss" onClick={() => onDismiss((s) => dismissNotice(s, notice.id))}>×</button>
    </div>
  );
}
