# Independent review — P2 Dossiers

Candidate: `2418b0ba8e170183d1e2bc5489f9f535b7a9380d` (PR #14); implementation `6ae4f9754150df488b6c1a5317273c2daaec3f48`; verified main `0f2e8c7c6896fda7caddaf6eddef627211e6b492`.

O1: pass — native session/CSRF unchanged; tenant membership looked up per request; owner mutation and scoped child resolution verified by visible and sealed tests, including mixed roles and revoked membership.
O2: pass — native CRUD and exact representation; persisted title/FK, zero read-only counters until P3; title-only writes; create/update/delete/read consistency.
O3: pass — native title contains filter, 20-item pagination, ascending IDs and scope before filtering/lookup; foreign parent/child and unknown filters verified.
O4: pass — additive migration, FK and nonempty-title constraint; migration dry-run clean; invalid/protected writes leave persisted state unchanged.
O5: pass — both locks, full gate, Frame diff, architecture registry and initial 10-event ledger verified. Fresh PostgreSQL 16.2 combined suite: 17 passed; original sealed Dossiers holdout: 2 passed via holdout.sh, digest `de3b9d2a486ebfea8d6b95ba7fc5d8e5600f7a96d00143243646812b211471b5`. P1 holdout included. No production or locked-test edits.

## Findings

No blocking findings. Files and exports match the Frame; native Django/DRF style compared with Accounts exemplars, no additional dependencies, service abstractions or auth/default changes. P3 remains responsible for derived nonzero counters and nonempty deletion restrictions. Nonblocking anyio pytest deprecation warning. The first standalone holdout invocation failed collection because pytest selected the external directory's root; the unchanged suite passed with `-c pytest.ini` (event 13), and the combined run had already passed (event 11). The failed invocation is retained in the append-only ledger (event 12).

Candidate CI backend/frontend both green. Published holdout must be exercised by the final PR CI before merge.

Verdict: approve
