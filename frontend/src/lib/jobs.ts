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

export function announcement(jobs: readonly JobItem[]): string {
  const running = jobs.find((j) => j.state === "running");
  const shown = running ?? [...jobs].reverse().find((j) => j.state !== "queued");
  return shown ? `${shown.name}: ${jobLine(shown)}` : "";
}

export function typedPaths(text: string): string[] {
  return text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
}
