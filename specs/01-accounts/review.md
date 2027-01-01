# Review — 01-accounts (final candidate)

Reviewed PR #12, exact candidate `e96ca160c6e633fa454b6f0f3085162d1ae297f2`, base `76e2fe6463e5913358e2503664cec918875447e6`. Historical review in PR #11 and the archived `feat/01-accounts` ref remains available.

## Obligations

O1: pass — native Django session login/logout and CSRF; no global auth changes; locked tests and sealed holdout pass.
O2: pass — authenticated membership-scoped queryset and stable organization ordering, with real pagination and cross-tenant denial.
O3: pass — native ORM constraints and additive migration, staff-only native admin; Django check and migration drift clean.
O4: pass — fresh PostgreSQL 16.2, 7 tests passed (6 locked + 1 baseline); sealed holdout 2 passed.
O5: pass — Frame and architecture checks and code/style inspection pass; no dependencies, protected paths or business code changed.

## Findings

- TEST-9 / GIT-7 — `.github/workflows/ci.yml:48` and `pytest.ini:4` — CI runs bare `python -m pytest`, whose configured testpaths are `backend/tests`. The required `holdout.sh publish` writes to `specs/01-accounts/holdout`, outside CI collection. TEST-9 explicitly requires CI to rerun published holdouts and states that only that run is proof. The exact candidate CI is green but does not execute the sealed holdout. Fix CI collection to explicitly include published holdouts, with operator authorization because CI config is protected; do not move/duplicate the holdout into the production Frame or weaken a gate. No merge or done transition until resolved.
- ROLE-5 — cross-family identity is unavailable. This is the documented fresh-session Advisor-as-Reviewer fallback, separate from the Executor; independent model-family review is not claimed.
- Previous GIT-1 trailer finding resolved. All six replay tree hashes match the original, lock anchor and original 15 ledger events unchanged, archived ref present. Full gate from main passes.

## Verification

- GitHub CI [53151956251](https://github.com/Anco91/document-collection-pilot/actions/runs/53151956251) completed successfully for the exact candidate. Backend Django check and pytest passed; frontend correctly skipped (no frontend yet).
- `phase.sh run-tests specs/01-accounts.md -- python -m pytest -q -p no:cacheprovider`: 7 passed in 5.23s; PostgreSQL 16.2; ledger event 16 at exact candidate, clean tree.
- Original sealed archive recovered privately. Digest `1f8160d04e29e42bbb29fd2bda05c7b0feb0373e7f19565feb84736b51101504` matches. First holdout invocation exited 2 due to pytest discovering its config outside the repository (event 17, preserved); corrected invocation explicitly used `-c pytest.ini` without changes to tests or configuration. `holdout.sh run` then returned 2 passed in 2.62s (event 18, same exact candidate and sealed digest).
- `manage.py check`: zero issues. `makemigrations --check --dry-run`: no changes. Non-blocking installed anyio pytest deprecation warning.
- Full `gate.sh`, `test-lock.sh`, `arch-check.sh`, `phase.sh check-diff`, locked blob equality, original six trees, protected-file diff and ledger verification passed. Ledger after new events: 18, head `e45680457c906cc8d424f0dcbed42080641ea645e1f22fbcd0a80915f6aeb31b`.
- Holdout remains private because integration verdict is changes. No tests, code, framework, approved design, CI or security settings modified.

Historical verdict (superseded): changes

All product obligations pass. Integration blocked only by the mandatory published-holdout CI proof; do not merge or advance to done until the protected CI issue is resolved and fresh final-candidate checks succeed.

## Authorized recovery — 2027-01-01

The operator explicitly authorized only the CI collection change and review publication. Separate fast-track PR #13 changed only `.github/workflows/ci.yml`, passed CI run 53189113176, and merged to main as `574e1614996b72a8e503799675e3fb6bfc3cdc51`. The Accounts Frame and original execution base remain unchanged; CI for PR #12 will test the integration tree with the updated workflow.

Re-reviewed exact HEAD `f26d1900b53f7595e701242b9febf4ac06c21533`: Django check clean, migration drift none, 7 tests passed (6.36s), holdout 2 passed (1.94s), same PostgreSQL 16.2, same sealed digest, green ledger events 19–20. Full gate, lock and Frame checks remain green. All product obligations pass; publish the sealed holdout now. The previous changes verdict is superseded by the approval below; integration still requires successful CI execution of the actual published holdout and final exact-HEAD verification.

Verdict: approve

## Final integration evidence

- Exact published candidate `10ed0297dc7caedeb1d2d67e555d8881920b0028`: fresh Django/migration checks pass, 7 tests passed (7.67s), sealed holdout 2 passed (2.59s), PostgreSQL 16.2. Ledger events 21–22, sealed digest unchanged. Published file byte-identical to sealed original.
- GitHub CI [53189330841](https://github.com/Anco91/document-collection-pilot/actions/runs/53189330841) green; logs confirm integration of candidate with main `574e1614996b72a8e503799675e3fb6bfc3cdc51`, 7 visible tests and 2 actual published holdout tests passed. TEST-9 resolved.
- `phase.sh advance specs/01-accounts.md done` accepted at the exact published candidate (event 23). Final housekeeping commit changes only phase ledger, review/handoff and status metadata. Merge only after fresh CI succeeds on that commit.
