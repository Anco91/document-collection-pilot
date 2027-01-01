# Review — 01-accounts

Reviewed PR #11 head `8306996cf9dfc93f8f64a333542ee22141502ccd`; implementation `1a57736a0b9df4ad27178f0cf3068b8d55ccf746`.

## Obligations

O1: pass — native Django session login/logout and CSRF; no global auth or middleware changes. API scenarios verify denial, session/CSRF rotation and invalidation.
O2: pass — membership queryset filters by authenticated user, joins organization and orders by organization_id; locked API tests verify isolation, roles and pagination.
O3: pass — native models, foreign keys, uniqueness and role constraints, additive migration and admin registration. Migration drift check and database/admin scenarios pass.
O4: pass — independent replay on disposable PostgreSQL 16.2, 7 passed (6 locked + 1 baseline); sealed holdout 2 passed. Ledger events 14–15 anchored to exact published implementation.
O5: pass — all new production interfaces documented in architecture registry and house style; no dependency changes. Frame and architecture checks pass.

## Findings

- GIT-1 / WF-10 / GIT-7 — commit `98ebda00a837c1773d906f99fdd827daa1a67a32` — full branch gate rejects missing mandatory Spec:/Track: fast trailer. This predates implementation. Advisor/PM must repair the history with authorized provenance-preserving procedure, then rerun the full gate and all required checks; do not bypass or weaken the guard. No product-code issue found.
- ROLE-3 — reviewer is a separate session from Executor; cross-model-family identity is not independently established by the available session metadata. PM must establish compliance before integration if required.

## Verification

- Exact implementation commit reused from local Git objects; remote PR-head difference was four bookkeeping files, all blob identities matched the local equivalent handoff tree. GitHub CI [53137288051](https://github.com/Anco91/document-collection-pilot/actions/runs/53137288051) succeeded on published PR head, backend Django check and pytest succeeded.
- `phase.sh run-tests specs/01-accounts.md -- python -m pytest -q -p no:cacheprovider`: 7 passed in 7.76s.
- `holdout.sh run`: sealed digest matched, 2 passed in 2.21s; archive kept private and not published on changes verdict.
- `test-lock.sh`, `arch-check.sh`, `phase.sh check-diff`: pass; locked file unchanged since anchor.
- `ledger.sh verify`: OK 15, head `1b40a6c24866bd916428aeee343113bff75707286595916e3cbbcccb243f2320`.
- `gate.sh specs/01-accounts.md --base 76e2fe6463e5913358e2503664cec918875447e6`: FAIL (1), missing trailer above. Executor-scoped gate with Advisor handoff base: OK.
- `manage.py check`: 0 issues; `makemigrations --check --dry-run`: no changes.
- No changes to protected design, framework, CI, settings beyond approved registration, tests, production files or dependencies during review. No UI in scope.

Verdict: changes

Do not merge or advance to done. All five product obligations pass; integration is blocked by the mandatory historical gate and independent-role provenance requirement.
