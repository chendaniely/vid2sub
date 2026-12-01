# Issue tracker

Work in this repo is tracked in its plans, not in an issue tracker: `docs/superpowers/plans/`, each
task with checkbox steps, plus the spec's scenario table and its Later list. A task's state is its
box, the plan's **Now** line and its closing commit (`docs(plan): 🤖 close Task N: …`).

Anything with a date or someone waiting on it is proposed to Dan as a ticket in his own tracker,
never filed silently. Dependabot's PRs are the only GitHub PRs besides each phase's own.

vid2sub has one more: after Phase 4 merges, its phase end's step 9 sends the results of the live
site, the first release and the install, with the status line's `merged` entry, in a short PR
from `phase-4-live`, since no phase start follows to carry them (the Phase 4 plan's Decision 1).

Work vid2sub owes the Spark's stack is tracked in local-ai, not here: its issues labelled
`notice/vid2sub` (`gh issue list -R chendaniely/local-ai -l notice/vid2sub`). When one lands here,
its issue is closed with a comment naming the commit (`AGENTS.md`, *Uses the Spark*). Those issues
are public, so they hold contract facts only.
