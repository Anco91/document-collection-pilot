#!/usr/bin/env bash
set -eu
here=$(CDPATH='' cd -- "$(dirname "$0")" && pwd -P)
runner=$here/benchmark.sh
export PILOT_MAX_SESSIONS=3 PILOT_ADVISOR_MODEL=gpt-6.2-astra PILOT_EXECUTOR_MODEL=gpt-6.2-sol PILOT_REVIEWER_MODEL=gpt-6.2-astra
bash "$runner" validate
if PILOT_MAX_SESSIONS=13 bash "$runner" validate; then exit 1; fi
if PILOT_MAX_SESSIONS=-1 bash "$runner" validate; then exit 1; fi
if PILOT_EXECUTOR_MODEL='; invalid' bash "$runner" validate; then exit 1; fi
if PILOT_REVIEWER_MODEL='' bash "$runner" validate; then exit 1; fi
[ "$(bash "$runner" classify 0 1)" = delivered ]
[ "$(bash "$runner" classify 4 1)" = checkpoint ]
[ "$(bash "$runner" classify 4 0)" = budget_without_delivery ]
[ "$(bash "$runner" classify 5 1)" = failed ]
[ "$(bash "$runner" classify 0 0)" = no_delivery ]
if GITHUB_EVENT_NAME=pull_request GITHUB_REF=refs/heads/main bash "$runner" run; then exit 1; fi
if GITHUB_EVENT_NAME=workflow_dispatch GITHUB_REF=refs/heads/other bash "$runner" run; then exit 1; fi
if GITHUB_EVENT_NAME=workflow_dispatch GITHUB_REF=refs/heads/main OPENAI_API_KEY='' bash "$runner" run; then exit 1; fi

# No provider calls: use fixed HTTP statuses and a fake credential.
for pair in '200 OK' '401 AUTHENTICATION_ERROR' '403 ACCESS_DENIED' '404 MODEL_UNAVAILABLE' '429 RATE_LIMITED' '503 PROVIDER_UNAVAILABLE' '000 PROVIDER_UNAVAILABLE' '302 UNKNOWN_ERROR'; do
  read -r http category <<<"$pair"
  [ "$(bash "$runner" provider-status "$http")" = "$category" ]
done
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cat >"$tmp/python" <<'STUB'
#!/usr/bin/env bash
case "$2" in
  unavailable-model) printf '404\n' ;;
  *) printf '200\n' ;;
esac
STUB
chmod +x "$tmp/python"
result=$(PATH="$tmp:$PATH" OPENAI_API_KEY=fake-test-key bash "$runner" provider-preflight)
[ "$result" = $'provider_advisor=OK\nprovider_executor=OK\nprovider_reviewer=OK' ]
if result=$(PATH="$tmp:$PATH" OPENAI_API_KEY=fake-test-key PILOT_EXECUTOR_MODEL=unavailable-model bash "$runner" provider-preflight); then exit 1; fi
[ "$result" = $'provider_advisor=OK\nprovider_executor=MODEL_UNAVAILABLE\nfailure_category=MODEL_UNAVAILABLE\nfailed_role=executor' ]
for pair in 'invalid_api_key AUTHENTICATION_ERROR' 'model_not_found MODEL_UNAVAILABLE' 'insufficient_quota QUOTA_EXCEEDED' 'rate_limit_exceeded RATE_LIMITED' 'permission_denied ACCESS_DENIED' 'unrecognized_field UNKNOWN_ERROR' 'bwrap: AGENT_RUNTIME_ERROR' 'opaque UNKNOWN_ERROR'; do
  read -r message category <<<"$pair"
  printf '%s fake-test-key NEVER_PRINT_THIS\n' "$message" >"$tmp/log"
  [ "$(bash "$runner" diagnose "$tmp/log")" = "$category" ]
done
printf 'error: unexpected argument fake-test-key\n' >"$tmp/log"
[ "$(bash "$runner" diagnose "$tmp/log")" = INVALID_CONFIGURATION ]

# Hosted CI runs the same native Codex config with no key/model usage.
if [ "${GITHUB_ACTIONS:-}" = true ]; then
  bash "$runner" sandbox-check
fi

# Authentication uses stdin and the isolated file-backed CLI state, not argv.
cat >"$tmp/codex" <<'STUB'
#!/usr/bin/env bash
set -eu
[ -z "${OPENAI_API_KEY:-}${CODEX_API_KEY:-}" ]
[ -n "${CODEX_HOME:-}" ]
[ "$1" = -c ] && [ "$2" = 'cli_auth_credentials_store="file"' ] && [ "$3" = login ]
case "$4" in
  --with-api-key)
    read -r key
    [ "$key" = fake-test-key ]
    touch "$CODEX_HOME/logged-in"
    printf 'NEVER_PRINT_THIS\n' ;;
  status) [ -f "$CODEX_HOME/logged-in" ] ;;
  *) exit 1 ;;
esac
STUB
chmod +x "$tmp/codex"
mkdir "$tmp/cli-home"
[ -z "$(PATH="$tmp:$PATH" OPENAI_API_KEY=fake-test-key PILOT_CODEX_HOME="$tmp/cli-home" bash "$runner" login-provider)" ]
[ -f "$tmp/cli-home/logged-in" ]
if PATH="$tmp:$PATH" OPENAI_API_KEY=wrong-key PILOT_CODEX_HOME="$tmp/cli-home" bash "$runner" login-provider; then exit 1; fi

# Local subscription preflight must refuse CI and API identities, and strip API keys.
(
  local_runner=$here/local-subscription.sh
  if CI=true bash "$local_runner" preflight; then exit 1; fi
  unset CI GITHUB_ACTIONS
  mkdir "$tmp/subscription-bin"
  cat >"$tmp/subscription-bin/codex" <<'STUB'
#!/usr/bin/env bash
set -eu
[ -z "${OPENAI_API_KEY:-}${CODEX_API_KEY:-}${CODEX_ACCESS_TOKEN:-}" ]
[ "$*" = 'login status' ]
printf '%s\n' "${STUB_STATUS:-Logged in using ChatGPT}" >&2
STUB
  cat >"$tmp/subscription-bin/python" <<'STUB'
#!/usr/bin/env bash
set -eu
[ -z "${OPENAI_API_KEY:-}${CODEX_API_KEY:-}${CODEX_ACCESS_TOKEN:-}" ]
case "$*" in 'backend/manage.py check'|'-m pytest -q') ;; *) exit 2 ;; esac
STUB
  chmod +x "$tmp/subscription-bin/"*
  export PATH="$tmp/subscription-bin:$PATH" OPENAI_API_KEY=fake-test-key CODEX_API_KEY=fake-test-key CODEX_ACCESS_TOKEN=fake-test-token
  if STUB_STATUS='API key configured - ***' bash "$local_runner" preflight; then exit 1; fi
  if PILOT_MAX_SESSIONS=13 bash "$local_runner" preflight; then exit 1; fi
  bash "$local_runner" preflight
)
