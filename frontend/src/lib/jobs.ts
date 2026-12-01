// The Jobs page's words (spec §17.2, §19.2, §19.3; S36): each job's stage, with the chunk or
// translation batch it is on ("transcribing 7/11"), what a finished one did, why one failed (its
// hint is shown beside it), and the one line the polite live region announces: the running job,
// else the one that finished last. Paths are typed one a line.

import type { JobItem } from "@/types";

const STAGES: Record<string, string> = {
  probe: "reading the video",
  hash: "checking the video",
  download: "downloading",
  detect: "detecting the language",
  decode: "decoding the audio",
  speech: "finding speech",
  transcribe: "transcribing",
  translate: "translating",
};

export function jobLine(j: JobItem): string {
  switch (j.state) {
    case "queued": return "waiting";
    case "running": {
      if (!j.stage) return "starting";
      if (j.waiting) return `waiting for the server (${j.waiting})${j.progress ? `, ${j.progress[0]}/${j.progress[1]}` : ""}`;
      const stage = STAGES[j.stage] ?? j.stage;
      return j.progress ? `${stage} ${j.progress[0]}/${j.progress[1]}` : stage;
    }
    case "done":
      if (j.status === "uncertain") return `the language is unclear: ${j.reason ?? ""}`.trim();
      if (j.status === "skipped") return "skipped: its subtitles are already there";
      return j.written.length ? `done: wrote ${j.written.join(", ")}` : "done: the subtitles were up to date";
    case "failed": return `failed: ${j.reason ?? "see the log"}`;
    case "cancelled": return "cancelled";
  }
}

/** The one line the polite live region says: the running job, else the one that finished last.
 * Given the jobs as they were before this change, a job that ended in it comes first, so when one
 * ends and the next starts in the same change a failure in the middle of a batch is still heard
 * ("a.mkv: failed: couldn't reach the server; b.mkv: starting"). */
export function announcement(jobs: readonly JobItem[], before: readonly JobItem[] | null = null): string {
  const live = (state: string) => state === "queued" || state === "running";
  const wasLive = (id: string) => {
    const was = before?.find((b) => b.id === id);
    return was === undefined || live(was.state); // a job unseen before ended within this change
  };
  const ended = before === null ? [] : jobs.filter((j) => !live(j.state) && wasLive(j.id));
  const running = jobs.find((j) => j.state === "running");
  const shown = [...ended, ...(running ? [running] : [])];
  if (shown.length === 0) {
    const last = [...jobs].reverse().find((j) => j.state !== "queued");
    if (last) shown.push(last);
  }
  return shown.map((j) => `${j.name}: ${jobLine(j)}`).join("; ");
}

/** What of a job the live region speaks of: its state, stage, chunk or batch, and any wait. */
export function spoken(jobs: readonly JobItem[]): string {
  return jobs.map((j) => `${j.id}|${j.state}|${j.stage}|${j.progress}|${j.waiting}`).join(",");
}

export function typedPaths(text: string): string[] {
  return text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
}
