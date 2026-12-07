# vid2sub: the front door for every command, for agents and people alike. `make help` lists the
# targets. The hooks and leaks recipes, and the three settings below, come from the
# plan-driven-development template; the rest is vid2sub's own. Kept to GNU make 3.81 features, so
# it runs on macOS as well as Linux. Its docs are read on GitHub, so there is no docs target
# (AGENTS.md, Commands). A command anyone will run more than once becomes a target here.

SHELL := /bin/bash
LEAKCHECK := uv run --quiet --script scripts/leakcheck.py
.DEFAULT_GOAL := help
.PHONY: setup build test test-utc test-js e2e demo demo-sidecar lint actionlint leaks check hooks live readme brand skills help

FRONTEND := frontend
# Each recipe line runs in its own shell, so nvm is loaded per line when it is there, and switched
# to the Node in frontend/.nvmrc (as recordings' Makefile does). Without nvm, or where nvm has no
# Node 22 (GitHub's ubuntu-24.04 image has nvm with none installed, so `nvm use` fails quietly), the
# Node on PATH runs (CI's, from setup-node), and frontend/scripts/check-node.mjs refuses one older
# than 22.
NVM := if [ -s "$$HOME/.nvm/nvm.sh" ]; then . "$$HOME/.nvm/nvm.sh" && nvm use --silent "$$(cat $(CURDIR)/$(FRONTEND)/.nvmrc)"; fi;

setup: ## Install the dev environment, the frontend's packages included
	uv sync --group dev
	cd $(FRONTEND) && $(NVM) npm ci

build: ## Build the frontend into src/vid2sub/web/www/ (vid2sub serve needs it)
	cd $(FRONTEND) && $(NVM) npm run build

test: ## Run the test suite
	uv run pytest

test-utc: ## Run the test suite under TZ=UTC, as on CI's Ubuntu runners
	TZ=UTC uv run pytest

test-js: ## Typecheck the frontend and run its Vitest tests
	cd $(FRONTEND) && $(NVM) npm run typecheck && VID2SUB_REQUIRE_SHINYREACT=1 npm test

e2e: build ## The browser tests against vid2sub serve --demo (installs Playwright's Chromium first)
	uv run playwright install chromium
	uv run pytest -m e2e

demo: build ## Serve a fresh copy of the demo episode, touching nothing else (needs ffmpeg)
	uv run vid2sub serve --demo

demo-sidecar: ## Remake demo/'s canned sidecar and subtitles with the pipeline and the canned engine
	uv run python scripts/demo_sidecar.py

lint: ## Lint with ruff
	uv run ruff check src tests

actionlint: ## Lint the GitHub workflows (actionlint, and shellcheck on run steps where installed)
	uvx --from 'actionlint-py==1.7.12.25' actionlint

leaks: ## The leak check over every tracked file (with this machine's denylist), then gitleaks over the whole history
	$(LEAKCHECK) --tracked
	gitleaks git --redact --no-banner -v --ignore-gitleaks-allow --log-opts="--all --full-history -m" --config .githooks/gitleaks.toml .

# CI sets VID2SUB_REQUIRE_FFMPEG=1, so check does too: a media test fails instead of skipping.
check: export VID2SUB_REQUIRE_FFMPEG = 1
check: test test-utc test-js lint leaks ## The suite, again under UTC, the frontend's tests, lint, leaks (CI also runs make e2e)

hooks: ## Turn this clone's leak and commit-message hooks on, after checking their tools and the denylist
	@command -v gitleaks >/dev/null || { echo "install gitleaks 8.19 or later first"; exit 1; }
	@gitleaks git --help >/dev/null 2>&1 || { echo "this gitleaks has no 'git' command: the hooks need 8.19 or later"; exit 1; }
	@command -v uv >/dev/null || { echo "install uv first"; exit 1; }
	@$(LEAKCHECK) --message /dev/null || { echo "the denylist is missing or invalid: stop and tell Dan"; exit 1; }
	@for hook in pre-commit commit-msg pre-push pre-merge-commit; do \
	  [ -x ".githooks/$$hook" ] || { echo ".githooks/$$hook is missing or not executable: copy the hooks in first"; exit 1; }; \
	done
	git config core.hooksPath .githooks
	@echo "hooks on for this clone"

live: ## The opt-in live tests against real models: set VID2SUB_LIVE_SPARK=1, VID2SUB_LIVE_SPEECH=1 or VID2SUB_LIVE_MLX=1 (tests/README.md)
	uv run pytest -m live

readme: ## Refresh the README's model table from the catalog
	uv run python -c "import re, pathlib; from vid2sub.catalog import readme_table; p = pathlib.Path('README.md'); t = p.read_text(encoding='utf-8'); p.write_text(re.sub(r'(<!-- models:start -->\n).*?(<!-- models:end -->)', lambda m: m.group(1) + readme_table() + m.group(2), t, flags=re.S), encoding='utf-8')"

brand: ## Regenerate frontend/src/theme.css from _brand.yml
	uv run scripts/brand_css.py

skills: ## Install the shinyreact and shadcn agent skills (local tooling, never committed)
	uvx library-skills install --claude --yes --skill shinyreact-build-app --skill shinyreact-convert-app
	$(NVM) npx skills add shadcn/ui --skill shadcn --agent claude-code --yes

help: ## List the targets
	@awk 'BEGIN {FS = ":.*## "} /^[a-z0-9-]+:.*## / {printf "  %-9s %s\n", $$1, $$2}' $(MAKEFILE_LIST)
