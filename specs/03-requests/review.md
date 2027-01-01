# Independent review — P3 Requests

Candidate `522325253fe550961cd8774e841d3b7e50b69399` (PR #15); implementation `54f33c4e56d16b84223d69da5f8778045b630660`; verified main `f530c68ebd1040ec8f6bdcd675e867334517d238`.

O1: pass — native session and CSRF unchanged; tenant membership, nested parent and flat object scope, owner/member precedence independently verified against visible and original sealed tests. Parent lookup precedes owner denial for nested foreign writes.
O2: pass — native CRUD and id/label/status representation, strict writable keys, pending-only pure predicate, atomic update/delete with row lock. No transition or submission endpoint. Visible tests R1–R4 and sealed scope and status cases pass.
O3: pass — persisted SQL count aggregates for all four statuses, no stored counters, protected dossier deletion with 409, empty deletion remains available. Visible R1/R4 and sealed multi-status regression pass.
O4: pass — additive Django migration, protected FK and required label, status choices/default/check, exact native choice filter and 20-item pagination; model and migration match Frame; Django check and migration dry-run clean. Visible R3/R5 and sealed relational constraint cases pass.
O5: pass — all three test locks, full gate, Frame diff, plan-check, architecture registry and append-only ledger pass. Fresh PostgreSQL 16.2: 24 visible and P1/P2 published holdout tests pass, original sealed P3 holdout separately passes 2 tests; digest `d9194e13aff486de9da4dc62f8103939478636dad8706e11ee5a5695d76b7875` verified by holdout.sh. Candidate CI backend/frontend both green.

## Findings

No blocking findings within the locked Frame. Compared every production path and signature against the five steps and the existing collection/accounts style exemplars: native models, generated migration, serializers, filters, permissions, viewsets and routes; pure domain function without Django imports. No new dependencies, protected paths, auth/config changes or locked-test edits. Atomic status mutation is present; concurrent submission/version allocation is explicitly P4, not claimed here. The original archive from the Advisor session is verified against the committed digest by the holdout tool. Independent fresh checkout/session used; distinct model family is not independently attested (ROLE-5 SHOULD). Anyio pytest deprecation warning is nonblocking. Fresh CI for the review publication is required before merge.

Verdict: approve
