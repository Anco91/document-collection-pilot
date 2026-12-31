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
