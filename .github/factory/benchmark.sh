#!/usr/bin/env bash
# Trusted runner entrypoint; no publication credentials, secret or raw log in results.
set -eu
die() { printf 'pilot-benchmark: %s\n' "$*" >&2; exit 2; }
validate() {
  case "${PILOT_MAX_SESSIONS:-}" in 3|6|9|12) ;; *) die 'session limit must be 3, 6, 9 or 12' ;; esac
  for model in "${PILOT_ADVISOR_MODEL:-}" "${PILOT_EXECUTOR_MODEL:-}" "${PILOT_REVIEWER_MODEL:-}"; do
    case "$model" in ''|-*|*[!A-Za-z0-9._/-]*) die 'invalid model identifier' ;; esac
    [ "${#model}" -le 80 ] || die 'model identifier too long'
  done
}
classify() {
  case "$1:$2" in
    0:0) printf no_delivery ;;
    0:*) printf delivered ;;
    4:0) printf budget_without_delivery ;;
    4:*) printf checkpoint ;;
    *) printf failed ;;
  esac
}
case "${1:-}" in
  validate) validate; exit 0 ;;
  classify) [ "$#" -eq 3 ] || die 'classify <exit> <delivered>'; classify "$2" "$3"; exit 0 ;;
  agent)
    [ "${AGENTS_FW_ORCHESTRATED:-}" = 1 ] || die 'agent must be launched by the factory'
    [ -n "${OPENAI_API_KEY:-}" ] && [ -n "${AGENTS_FW_MODEL:-}" ] || die 'missing agent configuration'
    # Keep workspace-write; outbound network is needed for the disposable PostgreSQL service.
    # These filters reduce ordinary child-env exposure, not malicious same-user access.
    exec codex -a never exec --sandbox workspace-write \
      -c sandbox_workspace_write.network_access=true \
      -c 'shell_environment_policy.filters={"*API_KEY*"="exclude","*TOKEN*"="exclude","GH_*"="exclude","GITHUB_*"="exclude","ACTIONS_*"="exclude"}' \
      --model "$AGENTS_FW_MODEL" -
    ;;
  run) ;;
  *) die 'usage: benchmark.sh validate | classify | agent | run' ;;
esac
validate
[ "${GITHUB_EVENT_NAME:-}" = workflow_dispatch ] && [ "${GITHUB_REF:-}" = refs/heads/main ] ||
  die 'trials require a manual dispatch from main'
[ -n "${OPENAI_API_KEY:-}" ] || die 'configure the OPENAI_API_KEY Actions secret first'
[ -n "${RUNNER_TEMP:-}" ] || die 'runner temp required'
[ -z "${GH_TOKEN:-}${GITHUB_TOKEN:-}" ] || die 'unexpected publication credential'
[ -z "$(git status --porcelain --untracked-files=no)" ] || die 'dirty starting tree'
bash .agents-fw/scripts/design-gate.sh check
base=$(git rev-parse HEAD)
before=$(awk -F'|' '$2 ~ /^[ \t]*[0-9]+[ \t]*$/ && $5 ~ /^[ \t]*done[ \t]*$/ {n++} END {print n+0}' specs/SPEC_MASTER.md)
git switch -q -c pilot-trial
git config user.name 'Factory benchmark'
git config user.email 'benchmark@localhost'
if git remote get-url origin >/dev/null 2>&1; then git remote remove origin; fi
out=$RUNNER_TEMP/pilot-results
mkdir -m 700 "$out"
export PILOT_RUNNER_SCRIPT="$(pwd -P)/.github/factory/benchmark.sh"
export AGENTS_FW_WORK_DIR="$RUNNER_TEMP/pilot-factory"
export AGENTS_FW_PUBLISH=local
export AGENTS_FW_ADVISOR_CMD='bash "$PILOT_RUNNER_SCRIPT" agent'
export AGENTS_FW_EXECUTOR_CMD="$AGENTS_FW_ADVISOR_CMD"
export AGENTS_FW_REVIEWER_CMD="$AGENTS_FW_ADVISOR_CMD"
export AGENTS_FW_ADVISOR_MODEL="$PILOT_ADVISOR_MODEL"
export AGENTS_FW_EXECUTOR_MODEL="$PILOT_EXECUTOR_MODEL"
export AGENTS_FW_REVIEWER_MODEL="$PILOT_REVIEWER_MODEL"
export AGENTS_FW_PROTECTED='requirements.txt pytest.ini backend/tests/test_environment.py'
export AGENTS_FW_MAX_TOTAL_SESSIONS="$PILOT_MAX_SESSIONS" AGENTS_FW_MAX_AGENT_SECONDS=900
export AGENTS_FW_HOST_RETRIES=0 AGENTS_FW_SUPERVISOR_RETRIES=0 AGENTS_FW_MAX_ATTEMPTS=2
# Do not expose the API key to ordinary verification subprocesses.
export AGENTS_FW_SETUP_CMD='env -u OPENAI_API_KEY -u CODEX_API_KEY bash -c "if [ -f frontend/pnpm-lock.yaml ]; then pnpm --dir frontend install --frozen-lockfile; fi"'
export AGENTS_FW_TEST_CMD='env -u OPENAI_API_KEY -u CODEX_API_KEY python -m pytest'
export AGENTS_FW_CHECK_CMD='env -u OPENAI_API_KEY -u CODEX_API_KEY bash -c "python backend/manage.py check && if [ -f frontend/pnpm-lock.yaml ]; then pnpm --dir frontend typecheck && pnpm --dir frontend build; fi"'
export AGENTS_FW_HOLDOUT_CMD='env -u OPENAI_API_KEY -u CODEX_API_KEY python -m pytest -c pytest.ini "$HOLDOUT_DIR"'
python -m pip freeze >"$out/python-dependencies.txt"
codex --version >"$out/codex-version.txt"
start=$(date +%s)
code=0
# Detailed run logs/holdouts can contain sensitive material: never print or upload them.
bash .agents-fw/scripts/factory-supervisor.sh run --max "$PILOT_MAX_SESSIONS" --jobs 1 >"$RUNNER_TEMP/pilot-factory.log" 2>&1 || code=$?
elapsed=$(($(date +%s)-start))
head=$(git rev-parse HEAD)
after=$(awk -F'|' '$2 ~ /^[ \t]*[0-9]+[ \t]*$/ && $5 ~ /^[ \t]*done[ \t]*$/ {n++} END {print n+0}' specs/SPEC_MASTER.md)
[ "$after" -ge "$before" ] || die 'delivery index regressed'
delivered=$((after-before))
sessions=0
[ ! -f "$AGENTS_FW_WORK_DIR/journal.tsv" ] || sessions=$(awk 'END {print NR}' "$AGENTS_FW_WORK_DIR/journal.tsv")
status=$(classify "$code" "$delivered")
# Explicitly disclose that an accepted local candidate is not a GitHub merge.
printf 'status=%s\nseed=%s\nhead=%s\nfactory_exit=%s\nsessions=%s\ndelivered=%s\nseconds=%s\nadvisor=%s\nexecutor=%s\nreviewer=%s\n' \
  "$status" "$base" "$head" "$code" "$sessions" "$delivered" "$elapsed" \
  "$PILOT_ADVISOR_MODEL" "$PILOT_EXECUTOR_MODEL" "$PILOT_REVIEWER_MODEL" >"$out/summary.txt"
cat "$out/summary.txt"
case "$status" in delivered|checkpoint) ;; *) exit 1 ;; esac
if [ "${PILOT_PRIVATE:-false}" = true ]; then
  # Exact-key check is a guard, not a proof of absence of credentials.
  python - "$base" <<'PY'
import os
import subprocess
import sys
key = os.environ["OPENAI_API_KEY"].encode()
data = subprocess.check_output(["git", "log", "--format=%B", "--binary", "-p", sys.argv[1] + "..HEAD"])
if key in data:
    sys.exit("candidate withheld: exact provider key detected")
PY
  git bundle create "$out/candidate.bundle" HEAD "^$base"
  git bundle verify "$out/candidate.bundle" >/dev/null
else
  printf '%s\n' 'Public repository: only summary and tool versions retained.'
fi
