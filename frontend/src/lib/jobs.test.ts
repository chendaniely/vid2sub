import { describe, expect, it } from "vitest";

import type { JobItem } from "@/types";

import { announcement, jobLine, typedPaths } from "./jobs";

const JOB: JobItem = { id: "j00000001", name: "a.mkv", path: "/films/a.mkv", state: "queued", stage: null, progress: null, status: null, reason: null, hint: null, written: [], notes: [], stopping: false, waiting: null, can_open: false };

describe("a job in words (spec §19.2: \"transcribing 7/11\")", () => {
  it("names the stage and the chunk or batch it is on", () => {
    expect(jobLine(JOB)).toBe("waiting");
    expect(jobLine({ ...JOB, state: "running" })).toBe("starting");
    expect(jobLine({ ...JOB, state: "running", stage: "decode" })).toBe("decoding the audio");
    expect(jobLine({ ...JOB, state: "running", stage: "transcribe", progress: [7, 11] })).toBe("transcribing 7/11");
    expect(jobLine({ ...JOB, state: "running", stage: "translate", progress: [1, 2] })).toBe("translating 1/2");
    expect(jobLine({ ...JOB, state: "running", stage: "something-new" })).toBe("something-new");
  });

  it("says a job is waiting for the server, with the kind of wait and where it was", () => {
    expect(jobLine({ ...JOB, state: "running", stage: "transcribe", progress: [1, 3], waiting: "connection" })).toBe("waiting for the server (connection), 1/3");
    expect(jobLine({ ...JOB, state: "running", stage: "detect", waiting: "refused" })).toBe("waiting for the server (refused)");
  });

  it("says what a finished job did, why one failed, and that one was cancelled", () => {
    expect(jobLine({ ...JOB, state: "done", status: "done", written: ["a.en.srt", "a.ja.srt"] })).toBe("done: wrote a.en.srt, a.ja.srt");
    expect(jobLine({ ...JOB, state: "done", status: "done" })).toBe("done: the subtitles were up to date");
    expect(jobLine({ ...JOB, state: "done", status: "skipped" })).toBe("skipped: its subtitles are already there");
    expect(jobLine({ ...JOB, state: "done", status: "uncertain", reason: "ja or zh?" })).toBe("the language is unclear: ja or zh?");
    expect(jobLine({ ...JOB, state: "failed", status: "failed", reason: "couldn't reach the server" })).toBe("failed: couldn't reach the server");
    expect(jobLine({ ...JOB, state: "failed" })).toBe("failed: see the log");
    expect(jobLine({ ...JOB, state: "cancelled" })).toBe("cancelled");
  });
});

describe("what the polite live region says (spec §19.3, S37)", () => {
  it("is the running job, else the one that finished last", () => {
    const running = { ...JOB, id: "j2", name: "b.mkv", state: "running" as const, stage: "transcribe", progress: [2, 3] as [number, number] };
    const done = { ...JOB, state: "done" as const, status: "done", written: ["a.en.srt"] };
    expect(announcement([done, running])).toBe("b.mkv: transcribing 2/3");
    expect(announcement([done, { ...JOB, id: "j3", name: "c.mkv" }])).toBe("a.mkv: done: wrote a.en.srt");
    expect(announcement([JOB])).toBe("");
  });

  it("names the job that ended before the one that started in the same change, so a failure is heard", () => {
    const before = [{ ...JOB, state: "running" as const, stage: "transcribe", progress: [3, 3] as [number, number] }, { ...JOB, id: "j2", name: "b.mkv" }];
    const failed = { ...before[0], state: "failed" as const, status: "failed", reason: "couldn't reach the server" };
    const started = { ...before[1], state: "running" as const };
    expect(announcement([failed, started], before)).toBe("a.mkv: failed: couldn't reach the server; b.mkv: starting");
    expect(announcement([{ ...failed, state: "done" as const, status: "done", written: ["a.en.srt"] }, { ...started, state: "queued" as const }], before)).toBe("a.mkv: done: wrote a.en.srt");
    // nothing ended in this change: only the running job
    expect(announcement([failed, started], [failed, started])).toBe("b.mkv: starting");
  });
});

describe("the paths box", () => {
  it("takes one path a line, trimmed, blank lines left out", () => {
    expect(typedPaths("  /films/a.mkv \n\n/films/b c.mkv\r\n")).toEqual(["/films/a.mkv", "/films/b c.mkv"]);
    expect(typedPaths("   ")).toEqual([]);
  });
});
