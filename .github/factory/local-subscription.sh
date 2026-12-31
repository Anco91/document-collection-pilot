#!/usr/bin/env bash
# Local-only benchmark. Never use a personal ChatGPT session in the public CI.
set -eu
die() { printf 'pilot-subscription: %s\n' "$*" >&2; exit 2; }
[ "$#" -eq 1 ] || die 'usage: local-subscription.sh preflight | run'
case "$1" in preflight|run) ;; *) die 'usage: local-subscription.sh preflight | run' ;; esac
[ -z "${CI:-}" ] && [ "${GITHUB_ACTIONS:-}" != true ] || die 'run this benchmark on a trusted local machine, not public CI'
root=$(git rev-parse --show-toplevel)
cd "$root"
[ -f specs/DESIGN_APPROVAL ] || die 'approved design required'
unset OPENAI_API_KEY CODEX_API_KEY CODEX_ACCESS_TOKEN OPENAI_BASE_URL GH_TOKEN GITHUB_TOKEN
status=$(codex login status 2>&1) || die 'sign in with ChatGPT using codex login'
printf '%s\n' "$status" | grep -qx 'Logged in using ChatGPT' || die 'ChatGPT login required; API login is not accepted'
case "${PILOT_MAX_SESSIONS:-3}" in 3|6|9|12) ;; *) die 'session limit must be 3, 6, 9 or 12' ;; esac
bash .agents-fw/scripts/design-gate.sh check
python backend/manage.py check
python -m pytest -q
printf 'subscription_preflight=OK\n'
[ "$1" = run ] || exit 0
branch=$(git symbolic-ref --quiet --short HEAD) || die 'use a dedicated trial branch'
case "$branch" in main|master) die 'use a dedicated trial branch, not main' ;; esac
[ -z "$(git status --porcelain --untracked-files=no)" ] || die 'commit your starting tree'
export AGENTS_FW_CODEX_AUTH_MODE=chatgpt_subscription AGENTS_FW_PUBLISH=local
export AGENTS_FW_ADVISOR_CMD='bash .agents-fw/scripts/agent-run.sh codex'
export AGENTS_FW_EXECUTOR_CMD="$AGENTS_FW_ADVISOR_CMD"
export AGENTS_FW_REVIEWER_CMD="$AGENTS_FW_ADVISOR_CMD"
export AGENTS_FW_PLANNER_CMD="$AGENTS_FW_ADVISOR_CMD"
export AGENTS_FW_ESCALATION_CMD="$AGENTS_FW_EXECUTOR_CMD"
export AGENTS_FW_ADVISOR_MODEL="${PILOT_ADVISOR_MODEL:-gpt-6.2-astra}"
export AGENTS_FW_EXECUTOR_MODEL="${PILOT_EXECUTOR_MODEL:-gpt-6.2-sol}"
export AGENTS_FW_REVIEWER_MODEL="${PILOT_REVIEWER_MODEL:-gpt-6.2-astra}"
export AGENTS_FW_PLANNER_MODEL="$AGENTS_FW_ADVISOR_MODEL"
export AGENTS_FW_ESCALATION_MODEL="$AGENTS_FW_EXECUTOR_MODEL"
export AGENTS_FW_MAX_TOTAL_SESSIONS="${PILOT_MAX_SESSIONS:-3}"
export AGENTS_FW_MAX_AGENT_SECONDS=900 AGENTS_FW_HOST_RETRIES=0 AGENTS_FW_SUPERVISOR_RETRIES=0
export AGENTS_FW_MAX_ATTEMPTS=2 AGENTS_FW_LEGACY_UNAPPROVED=0
export AGENTS_FW_PROTECTED='requirements.txt pytest.ini backend/tests/test_environment.py'
export AGENTS_FW_SETUP_CMD='if [ -f frontend/pnpm-lock.yaml ]; then pnpm --dir frontend install --frozen-lockfile; fi'
export AGENTS_FW_TEST_CMD='python -m pytest'
export AGENTS_FW_CHECK_CMD='python backend/manage.py check && if [ -f frontend/pnpm-lock.yaml ]; then pnpm --dir frontend typecheck && pnpm --dir frontend build; fi'
export AGENTS_FW_HOLDOUT_CMD='python -m pytest -c pytest.ini "$HOLDOUT_DIR"'
unset AGENTS_FW_AGENT_CMD AGENTS_FW_METER_CMD AGENTS_FW_MAX_COST_MICROS
exec bash .agents-fw/scripts/factory-supervisor.sh run --max "$AGENTS_FW_MAX_TOTAL_SESSIONS" --jobs 1
