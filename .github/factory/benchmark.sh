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
# Only finite categories cross the runner boundary; never echo provider responses.
provider_status() {
  case "$1" in
    200) printf OK ;;
    401) printf AUTHENTICATION_ERROR ;;
    403) printf ACCESS_DENIED ;;
    404) printf MODEL_UNAVAILABLE ;;
    429) printf RATE_LIMITED ;;
    000|5[0-9][0-9]) printf PROVIDER_UNAVAILABLE ;;
    *) printf UNKNOWN_ERROR ;;
  esac
}
probe_model() {
  # Metadata only, no inference, no redirects and no response body or key in logs.
  python - "$1" <<'PYTHON'
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

try:
    request = urllib.request.Request(
        "https://api.openai.com/v1/models/" + urllib.parse.quote(sys.argv[1], safe=""),
        headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]},
    )
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=15) as response:
        print(response.status)
except urllib.error.HTTPError as error:
    print(error.code)
except (OSError, ValueError):
    print("000")
PYTHON
}
provider_preflight() {
  for role in advisor executor reviewer; do
    case "$role" in
      advisor) model=$PILOT_ADVISOR_MODEL ;;
      executor) model=$PILOT_EXECUTOR_MODEL ;;
      reviewer) model=$PILOT_REVIEWER_MODEL ;;
    esac
    http=$(probe_model "$model" 2>/dev/null) || http=000
    category=$(provider_status "$http")
    printf 'provider_%s=%s\n' "$role" "$category"
    if [ "$category" != OK ]; then
      printf 'failure_category=%s\nfailed_role=%s\n' "$category" "$role"
      return 1
    fi
  done
}
diagnose() {
  # Heuristic hints only: provider/agent logs are untrusted; no raw lines escape.
  local log=$1
  if grep -Eiq 'insufficient_quota|quota exceeded|billing_hard_limit' "$log"; then printf QUOTA_EXCEEDED
  elif grep -Eiq 'model_not_found|model .*not (found|supported|available)' "$log"; then printf MODEL_UNAVAILABLE
  elif grep -Eiq 'invalid_api_key|401 Unauthorized|not logged in|authentication failed' "$log"; then printf AUTHENTICATION_ERROR
  elif grep -Eiq '403 Forbidden|permission_denied' "$log"; then printf ACCESS_DENIED
  elif grep -Eiq '429 Too Many Requests|rate_limit_exceeded' "$log"; then printf RATE_LIMITED
  elif grep -Eiq 'unexpected argument|unknown field|invalid type|error parsing|failed to parse|error loading config|unrecognized field' "$log"; then printf INVALID_CONFIGURATION
  elif grep -Eiq 'failed to initialize|failed to create session|error creating thread|bwrap:|read-only file system' "$log"; then printf AGENT_RUNTIME_ERROR
  elif grep -Eiq '50[0234] (Bad Gateway|Service Unavailable|Gateway Timeout|Internal Server Error)|connection refused|connection timed out' "$log"; then printf PROVIDER_UNAVAILABLE
  else printf UNKNOWN_ERROR
  fi
}
login_provider() {
  [ -n "${PILOT_CODEX_HOME:-}" ] && [ -n "${OPENAI_API_KEY:-}" ] || return 1
  # The CLI auth store lives only in a dedicated, disposable runner directory.
  # Never include login output in the public report.
  printf '%s\n' "$OPENAI_API_KEY" |
    env -u OPENAI_API_KEY -u CODEX_API_KEY CODEX_HOME="$PILOT_CODEX_HOME" \
      codex -c 'cli_auth_credentials_store="file"' login --with-api-key >/dev/null 2>&1 || return 1
  env -u OPENAI_API_KEY -u CODEX_API_KEY CODEX_HOME="$PILOT_CODEX_HOME" \
    codex -c 'cli_auth_credentials_store="file"' login status >/dev/null 2>&1
}
codex_config=(
  -c sandbox_workspace_write.network_access=true
  -c 'shell_environment_policy.exclude=["*API_KEY*","*TOKEN*","GH_*","GITHUB_*","ACTIONS_*"]'
)
case "${1:-}" in
  validate) validate; exit 0 ;;
  classify) [ "$#" -eq 3 ] || die 'classify <exit> <delivered>'; classify "$2" "$3"; exit 0 ;;
  provider-status) [ "$#" -eq 2 ] || die 'provider-status <http>'; provider_status "$2"; exit 0 ;;
  provider-preflight) validate; [ -n "${OPENAI_API_KEY:-}" ] || die 'missing provider credential'; provider_preflight; exit $? ;;
  login-provider) login_provider; exit $? ;;
  diagnose) [ "$#" -eq 2 ] || die 'diagnose <log>'; diagnose "$2"; exit 0 ;;
  sandbox-check)
    # Exercise the exact configuration used by exec, with no inference.
    exec codex "${codex_config[@]}" -c 'sandbox_mode="workspace-write"' sandbox -- python -m pytest -q
    ;;
  agent)
    [ "${AGENTS_FW_ORCHESTRATED:-}" = 1 ] || die 'agent must be launched by the factory'
    [ -n "${OPENAI_API_KEY:-}" ] && [ -n "${AGENTS_FW_MODEL:-}" ] || die 'missing agent configuration'
    # Keep workspace-write; outbound network is needed for the disposable PostgreSQL service.
    # These filters reduce ordinary child-env exposure, not malicious same-user access.
    [ -n "${PILOT_CODEX_HOME:-}" ] || die 'missing isolated Codex home'
    export CODEX_HOME="$PILOT_CODEX_HOME" CODEX_API_KEY="$OPENAI_API_KEY"
    exec codex -a never exec --strict-config --sandbox workspace-write \
      -c 'cli_auth_credentials_store="file"' "${codex_config[@]}" \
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
out=$RUNNER_TEMP/pilot-results
mkdir -m 700 "$out"
if ! provider_preflight >"$out/provider.txt"; then
  printf 'status=provider_preflight_failed\nsessions=0\ndelivered=0\n' >"$out/summary.txt"
  cat "$out/provider.txt" "$out/summary.txt"
  exit 1
fi
cat "$out/provider.txt"
export PILOT_CODEX_HOME
PILOT_CODEX_HOME=$(mktemp -d "$RUNNER_TEMP/pilot-codex-home.XXXXXX")
trap 'rm -rf -- "$PILOT_CODEX_HOME"' EXIT
if ! login_provider; then
  printf 'status=provider_login_failed\nfailure_category=AUTHENTICATION_ERROR\nsessions=0\ndelivered=0\n' >"$out/summary.txt"
  cat "$out/summary.txt"
  exit 1
fi
printf 'provider_cli_login=OK\n' >>"$out/provider.txt"
printf 'provider_cli_login=OK\n'
base=$(git rev-parse HEAD)
before=$(awk -F'|' '$2 ~ /^[ \t]*[0-9]+[ \t]*$/ && $5 ~ /^[ \t]*done[ \t]*$/ {n++} END {print n+0}' specs/SPEC_MASTER.md)
git switch -q -c pilot-trial
git config user.name 'Factory benchmark'
git config user.email 'benchmark@localhost'
if git remote get-url origin >/dev/null 2>&1; then git remote remove origin; fi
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
if [ "$code" -eq 5 ]; then
  category=UNKNOWN_ERROR
  if [ -f "$AGENTS_FW_WORK_DIR/journal.tsv" ]; then
    IFS=$'\t' read -r timestamp slice role agent_code elapsed_agent log model cost < <(tail -n 1 "$AGENTS_FW_WORK_DIR/journal.tsv") || true
    case "${role:-}" in advisor|executor|reviewer|escalation) printf 'failed_role=%s\n' "$role" >>"$out/summary.txt" ;; esac
    case "${agent_code:-}" in ''|*[!0-9]*) ;; *) printf 'agent_exit=%s\n' "$agent_code" >>"$out/summary.txt" ;; esac
    case "${log:-}" in
      "$AGENTS_FW_WORK_DIR"/logs/*.log)
        if [ -f "$log" ] && [ ! -L "$log" ] && [ "$(dirname "$log")" = "$AGENTS_FW_WORK_DIR/logs" ]; then
          category=$(diagnose "$log")
        fi ;;
    esac
  fi
  printf 'failure_category=%s\n' "$category" >>"$out/summary.txt"
fi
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
