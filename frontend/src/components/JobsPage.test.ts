import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import type { JobItem } from "@/types";

import { JobsPage } from "./JobsPage";

const JOB: JobItem = { id: "j00000001", name: "<img src=x>.mkv", path: "/films/<img src=x>.mkv", state: "running", stage: "transcribe", progress: [7, 11], status: null, reason: null, hint: null, written: [], notes: [], stopping: false, waiting: null, can_open: false };

function render(jobs: JobItem[]): string {
  const noop = () => undefined;
  return renderToStaticMarkup(createElement(JobsPage, { jobs, onSubmit: noop, onCancel: noop, onOpen: noop }));
}

describe("the Jobs page (spec §19.2, §19.3; S36)", () => {
  it("shows a running job's stage and chunk, with a bar and Cancel, and announces it politely", () => {
    const html = render([JOB]);
    expect(html).toContain("transcribing 7/11");
    expect(html).toMatch(/<progress[^>]*value="7"[^>]*max="11"/);
    expect(html).toContain('data-testid="job-cancel"');
    expect(html).toMatch(/role="status" aria-live="polite"[^>]*data-testid="jobs-announce">&lt;img src=x&gt;\.mkv: transcribing 7\/11</);
  });

  it("shows names, reasons and hints as text, never markup", () => {
    const html = render([{ ...JOB, state: "failed", reason: "<b>down</b>", hint: "is `make tunnel` running?" }]);
    expect(html).not.toContain("<img");
    expect(html).not.toContain("<b>");
    expect(html).toContain("failed: &lt;b&gt;down&lt;/b&gt;");
    expect(html).toContain("→ is `make tunnel` running?");
  });

  it("offers Open in editor only for a job that is done, and Cancel only while it can stop", () => {
    const done = render([{ ...JOB, state: "done", status: "done", progress: null, can_open: true }]);
    expect(done).toContain('data-testid="job-open"');
    expect(done).not.toContain('data-testid="job-cancel"');
    expect(render([{ ...JOB, state: "cancelled" }])).not.toContain('data-testid="job-cancel"');
    expect(render([{ ...JOB, state: "queued", stage: null, progress: null }])).toContain('data-testid="job-cancel"');
  });

  it("says a cancelled job is stopping, as the engine says, until it stops", () => {
    const html = render([{ ...JOB, stopping: true }]);
    expect(html).toMatch(/data-stopping="true"/);
    expect(html).toMatch(/<button[^>]*disabled=""[^>]*data-testid="job-cancel">Stopping…</);
  });

  it("says there are no jobs yet", () => {
    expect(render([])).toContain("No jobs yet.");
  });
});
