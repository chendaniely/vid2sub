import { type FormEvent, useState } from "react";

import { announcement, jobLine, typedPaths } from "@/lib/jobs";
import type { JobItem } from "@/types";

const button = "rounded-md border border-input bg-background px-2 py-1 text-sm focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-ring disabled:opacity-50";

/** The minimal Jobs page (spec §19.2, S36): full paths typed into a box, one a line, become jobs
 * on the engine's queue, which runs one at a time (§17.1). Each job shows its stage and the chunk
 * or translation batch it is on ("transcribing 7/11"), with a bar for the chunks; the running job,
 * else the last to finish, is announced in a polite live region (§19.3, S37). Cancel takes a
 * queued job out, or stops the running one before its next chunk or batch (Decision 7), so it
 * says "Stopping…" until then, in every tab (the engine's `stopping`). A failed job shows its
 * reason and the fix (§17.3); a finished one opens in the editor. The jobs are the engine's, so
 * every tab shows them and closing a tab cancels nothing. Every name and reason is plain text
 * (§6.3). */
export function JobsPage({ jobs, onSubmit, onCancel, onOpen }: {
  jobs: readonly JobItem[];
  onSubmit: (paths: string[]) => void;
  onCancel: (id: string) => void;
  onOpen: (path: string) => void;
}) {
  const [text, setText] = useState("");
  const [stopping, setStopping] = useState<ReadonlySet<string>>(new Set());
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const paths = typedPaths(text);
    if (!paths.length) return;
    onSubmit(paths);
    setText("");
  };
  const cancel = (id: string) => {
    setStopping((s) => new Set(s).add(id));
    onCancel(id);
  };
  return (
    <div className="flex h-full min-h-0 flex-col gap-3 overflow-y-auto p-4" data-testid="jobs-page">
      <form className="flex flex-col gap-2" onSubmit={submit}>
        <label htmlFor="jobs-paths" className="text-sm font-bold">Videos to make subtitles for: one full path a line</label>
        <textarea id="jobs-paths" rows={3} className="rounded-md border border-input bg-background px-2 py-1 font-mono text-sm focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-ring" value={text} onChange={(e) => setText(e.target.value)} placeholder="/full/path/to/Show - S01E01.mkv" spellCheck={false} data-testid="jobs-paths" />
        <div className="flex items-center gap-2 text-sm">
          <button type="submit" className="rounded-md bg-primary px-3 py-1 font-bold text-primary-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-50" disabled={!typedPaths(text).length} data-testid="jobs-start">Start</button>
          <span className="text-muted-foreground">They run one at a time, with the session's targets and formats (Settings). Closing this tab cancels nothing.</span>
        </div>
      </form>
      <p role="status" aria-live="polite" className="sr-only" data-testid="jobs-announce">{announcement(jobs)}</p>
      {jobs.length === 0 ? (
        <p className="text-muted-foreground">No jobs yet.</p>
      ) : (
        <ol aria-label="Jobs" className="flex flex-col gap-2" data-testid="jobs-list">
          {jobs.map((j) => {
            const asked = j.stopping || stopping.has(j.id); // the engine's word, or this tab's click
            return (
            <li key={j.id} className="flex flex-col gap-1 rounded-md border border-border bg-card p-2 text-sm" data-testid="job" data-state={j.state} data-stopping={j.stopping || undefined}>
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-bold break-all">{j.name}</span>
                <span className={j.state === "failed" ? "text-destructive" : "text-muted-foreground"} data-testid="job-line">{jobLine(j)}</span>
                <span className="ml-auto flex gap-2">
                  {(j.state === "queued" || j.state === "running") && (
                    <button type="button" className={button} onClick={() => cancel(j.id)} disabled={asked} data-testid="job-cancel">
                      {asked ? "Stopping…" : "Cancel"}
                    </button>
                  )}
                  {j.can_open && <button type="button" className={button} onClick={() => onOpen(j.path)} data-testid="job-open">Open in editor</button>}
                </span>
              </div>
              {j.state === "running" && j.progress && (
                <progress className="h-1.5 w-full accent-(--brand-orange)" value={j.progress[0]} max={j.progress[1]} aria-label={`${j.name}: ${jobLine(j)}`} />
              )}
              {j.hint && <span data-testid="job-hint">→ {j.hint}</span>}
              {j.notes.map((note, k) => <span key={k} className="text-muted-foreground">{note}</span>)}
            </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}
