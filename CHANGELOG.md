# Changelog

## 2026-11-30: the leak guards from plan-driven-development 71a6b6b

vid2sub takes plan-driven-development 71a6b6b (Q&A items 62–67). Its git hooks check every
commit, message, merge and push for secrets, private addresses and the terms on Dan's private
denylist, and refuse pushes to `main`, tags and force pushes; `make hooks` turns them on.
`make leaks` adds the leak check to the gitleaks history scan. CI's `leaks` job adds the leak
check over every tracked file and every commit since a baseline, and a `shellcheck` job checks
the hooks. vid2sub's one gitleaks allow, for its fake fixture key, moves into
`.githooks/gitleaks.toml`. Dependabot proposes no version less than a week old. `docs/agents/`
holds the close and wip message templates and the tracker doc. `phase-2` has a standing push OK
from here.

## 2026-10-23: plan-driven-development adopted

vid2sub now follows plan-driven-development (`AGENTS.md`). M1, the command line end to end, was
built and merged on 2026-10-15 (#2) before the workflow existed, and counts as Phase 1. Phases
2–4 are M2 (the editor), M3 (adding, reviewing, every platform) and M4 (Pages and releases), each
with its own plan and pull request.

The kickoff added `make check`, `make help`, `make test-utc`, `make leaks` and `make hooks`; the
spec's status line, Outline, Scenarios, Open items and Revisions; and `docs/architecture.md`. It
moved the playback audio and the cache from M3 into Phase 2, so the editor has sound for any
episode, and made M1's exit test Phase 2's first task.
