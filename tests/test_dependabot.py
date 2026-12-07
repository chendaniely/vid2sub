"""Dependabot watches every lock vid2sub is built from, on Fridays (spec §23.1): the GitHub
Actions pins, uv's lock and the frontend's npm lock, since ui.js runs on the engine's own origin
and an advisory against one of its packages must raise a pull request too (the Phase 2 plan's
Decision 35, from the kickoff council's security finding 7)."""

from pathlib import Path

import yaml

DEPENDABOT = Path(__file__).resolve().parents[1] / ".github" / "dependabot.yml"
FRIDAYS = {"interval": "weekly", "day": "friday"}


def test_dependabot_watches_the_frontends_npm_lock_on_fridays_as_it_does_the_others():
    updates = yaml.safe_load(DEPENDABOT.read_text(encoding="utf-8"))["updates"]
    watched = {(u["package-ecosystem"], u["directory"]): u["schedule"] for u in updates}
    assert set(watched) == {("github-actions", "/"), ("uv", "/"), ("npm", "/frontend")}
    assert all(schedule == FRIDAYS for schedule in watched.values())
