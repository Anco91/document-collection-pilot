---
id: 03-requests
status: done
phase: done
branch: feat/03-requests
tier: medium
locked_at: ac9b88eac75eb1272f271fdad1b86492101805e0
locked_tests:
  - backend/tests/test_requests.py
holdout_sha: d9194e13aff486de9da4dc62f8103939478636dad8706e11ee5a5695d76b7875
---

# 03 — Requests: pending CRUD, status rules and derived counters

Master: `specs/SPEC_MASTER.md`; sealed design: `specs/PROJECT_DESIGN.md`. Rules: WF-3/7, ROLE-1..4, BE-1..9, TEST-1..5/9, GIT-7. Continue the plain sub-spec format of P1/P2 and fixed approved DAG.

## Goal

Owners create, rename and delete pending document requests; authorized members read them. Dossier counters reflect all persisted request statuses, and nonempty dossiers cannot be deleted. P4 alone adds submissions and transitions.

## Kickoff

- Product: deliver request CRUD and the pending-only portion of S3/S7/S9, plus derived counters and nonempty dossier protection; unblocks P4. No submission or decision endpoints.
- Architect: reuse the collection app, scoped DRF viewsets, native django-filter, membership and session defaults. The nested parent and flat detail both require tenant scope. Keep status policy pure and relational constraints native.
- Skeptic: verify foreign dossier/request IDs, member vs owner across organizations, status/payload injection, nonpending denial, every status counter, filter pagination, failed writes and unchanged P1/P2 behavior. Nonpending states are seeded only in test fixtures, not through an invented API.
- Decision: one additive request model, native CRUD and status filter, pure pending predicate, protected dossier FK and explicit HTTP 409. No stored counters, repository, transition actions, auth changes or new dependencies. Label uses the existing 255-character nonblank convention.

## Acceptance criteria

1. Owner session POST `{label}` to dossier requests creates one pending row (201); GET nested paginated list and flat detail return precisely id, label, status (200); PATCH label only (200) and DELETE (204) allowed only while pending. IDs are positive integers; detail and list agree. Unknown request is 404.
2. Members can read local requests, not create/patch/delete (403). Unknown/foreign organization, foreign or unknown parent dossier and foreign request IDs under an authorized tenant return 404, including member mutations on foreign parents/objects. Anonymous/logged-out access denied; invalid/missing CSRF denied. No owner authority from a different organization.
3. Label required, nonblank and max 255; reject protected/unknown keys including id, status, organization, organization_id, dossier, dossier_id and counters (400) on POST/PATCH. Status is server-owned, default pending; submitted/accepted/rejected requests reject PATCH/DELETE with 409; no state or label changes on refusal.
4. Lists use existing pagination (20), ascending ID and only declared `status` exact choice filter. Invalid status filter returns 400. Unknown filters are ignored per native behavior; scope cannot be overridden. Flat details scoped through dossier.organization. Dossier detail/list derive total and all four status counts from persisted rows, including after request creation and deletion. Nonempty dossier DELETE returns 409 without deleting anything; empty dossier DELETE still 204.
5. Additive migration and relational constraints match approved data design. No stored counters or submission table; existing P1/P2 locked tests and published holdouts remain green; P3 tests and holdout use disposable PostgreSQL.

## Interaction contract

| Scenario | Entrypoints | Preconditions | Ordered interactions | Expected outcomes | Invariants |
|---|---|---|---|---|---|
| R1 (S3/S7) | nested requests list, flat request detail, dossier list/detail | local owner, empty dossier | POST→list/detail→PATCH→dossier DELETE→request DELETE→list/detail→dossier DELETE | 201 pending, 200 updated, 409 nonempty, 204, empty/404, 204 | FK from path; counters 0→1→0; consistent persisted rows |
| R2 (S2/S8/S9) | same | owners of disjoint orgs, member of A and owner of B | A/B create dossiers and A request; B guesses foreign paths; member reads A, attempts mutations; anonymous/invalid CSRF/logout | local reads 200; foreign 404; local member writes 403; unsafe invalid sessions denied | no leaks or mutations; roles scoped by organization |
| R3 | same | owner, pending request | invalid labels/keys on create and patch; reread | 400; same label/status/count | payload cannot override parent or status |
| R4 (S7) | flat detail and dossier detail/list | persisted fixtures for all four statuses, separate dossier | attempt patch/delete for each nonpending state; read lists/counters; delete dossier | 409, exact per-status counts, 409 | no mutation; counts derived, not stored |
| R5 (S9) | nested request list | >20 pending in one dossier, other statuses and other dossiers/tenants | status filter page 1+2; unfiltered/invalid/foreign parent | scoped count/results, stable order, 400/404 | filter cannot override parent or tenant |

## Obligations

1. Native Django/DRF session, CSRF, organization membership and parent/object scoping protect each request entrypoint, preserving 404/403 precedence.
2. Native request CRUD exposes approved representation, rejects unauthorized fields, and enforces pending-only mutations; no status transitions or submission endpoints in P3.
3. Dossier list/detail derive all status counters from persisted requests; nonempty deletion fails without side effects; P2 CRUD remains compatible.
4. Additive schema uses protected dossier FK, required label, server-owned valid status and native exact filter/pagination; invalid writes cannot change persistence.
5. All locked tests, prior published holdouts and original sealed P3 holdout pass on fresh disposable PostgreSQL; Frame and registry pass.

## Implementation plan

| Step | Paths | How | Why | Verify |
|---|---|---|---|---|
| 1 | backend/collection/models.py, backend/collection/migrations/0002_documentrequest.py | Append DocumentRequest(models.Model) with dossier FK Dossier on_delete=PROTECT related_name="requests", label CharField(max_length=255), nested Status(models.TextChoices) PENDING/SUBMITTED/ACCEPTED/REJECTED with lowercase values, status CharField(max_length=9, choices=Status.choices, default=Status.PENDING); CheckConstraint ~Q(label="") name request_label_nonempty and Q(status__in=["pending","submitted","accepted","rejected"]) name request_status_valid. Generate additive migration with Django; retain Dossier unchanged. | relational source, protect nonempty parent | Django check, migration dry-run, R1/R3/R4 |
| 2 | backend/libs/collection_domain/requests.py | Pure can_modify_request(status: str) -> bool returns status == "pending"; namespace packages use existing backend pythonpath; no Django imports. | isolate pending mutation rule; P4 can extend domain later | direct behaviour test and R4 |
| 3 | backend/collection/serializers.py, backend/collection/filters.py | Add DocumentRequestSerializer(ModelSerializer) fields id,label,status; id/status read-only; label nonblank required max 255; to_internal_value rejects keys other than label exactly like DossierSerializer. Add DocumentRequestFilter(FilterSet) Meta model DocumentRequest fields=["status"] using native choices. Replace DossierSerializer.get_counters with obj.requests.aggregate(total=Count("id"), pending=Count("id",filter=Q(status=...)), submitted/accepted/rejected likewise); no persisted counters. | stable strict contracts and SQL-derived counts | R1/R3/R4/R5 |
| 4 | backend/collection/views.py | Define Conflict(APIException) status_code=409; DossierViewSet.perform_destroy catches ProtectedError from instance.delete() and raises Conflict. Add RequestMembershipPermission(OrganizationMembershipPermission).has_permission: call super, if view has membership and nested dossier_id resolve view.get_dossier() before returning super result, so foreign parent is 404 even for local member POST; inherit object permission. DocumentRequestViewSet(ModelViewSet) uses IsAuthenticated and RequestMembershipPermission, DocumentRequestSerializer and native DocumentRequestFilter, same HTTP methods as DossierViewSet. get_dossier() uses get_object_or_404 on Dossier by pk=dossier_id and membership.organization_id. get_queryset returns none for swagger_fake_view; otherwise scopes dossier__organization_id by verified membership, narrows nested routes to get_dossier().pk, orders by id; for partial_update/destroy select_for_update. perform_create saves dossier from get_dossier; update and destroy wrap native super methods in transaction.atomic (partial_update calls update), perform_update/perform_destroy reject nonpending via can_modify_request before native save/delete. | native CRUD, legal mutation and isolation; row lock protects future P4 status race | R1/R2/R3/R4/R5 |
| 5 | backend/collection/urls.py, ARCHITECTURE.md | Keep existing Dossier routes; add organizations/<int:organization_id>/dossiers/<int:dossier_id>/requests/ GET list/POST create and organizations/<int:organization_id>/requests/<int:pk>/ GET retrieve/PATCH partial_update/DELETE destroy. Register all new public components and domain library, update collection/registry/house style. | stable nested list and flat detail, reuse | full regression, arch-check |

## Frame

### Create

| Path | Role | Exports (signatures) |
|---|---|---|
| `backend/collection/migrations/0002_documentrequest.py` | migration | Migration(migrations.Migration) |
| `backend/libs/collection_domain/requests.py` | pure domain | can_modify_request(status: str) -> bool |

### Modify

| Path | Change |
|---|---|
| `backend/collection/models.py` | append DocumentRequest(models.Model), nested Status(models.TextChoices) |
| `backend/collection/serializers.py` | DossierSerializer.get_counters(obj); DocumentRequestSerializer(ModelSerializer).to_internal_value(data) |
| `backend/collection/filters.py` | DocumentRequestFilter(FilterSet) |
| `backend/collection/views.py` | Conflict(APIException), DossierViewSet.perform_destroy(instance), RequestMembershipPermission.has_permission(request,view), DocumentRequestViewSet(ModelViewSet).get_dossier(), get_queryset(), perform_create(serializer), update(request,*args,**kwargs), destroy(request,*args,**kwargs), perform_update(serializer), perform_destroy(instance) |
| `backend/collection/urls.py` | urlpatterns: append two paths |
| `ARCHITECTURE.md` | new exports, domain path and updated registry |

### Read (allow-list)

- `ARCHITECTURE.md`, `specs/PROJECT_DESIGN.md`, `specs/01-accounts.md`, `specs/02-dossiers.md`
- `backend/accounts/models.py`, `backend/accounts/permissions.py`, `backend/config/settings.py`, `backend/collection/models.py`, `backend/collection/serializers.py`, `backend/collection/filters.py`, `backend/collection/views.py`, `backend/collection/urls.py`, `backend/collection/migrations/0001_initial.py`
- `backend/tests/test_environment.py`, `backend/tests/test_accounts.py`, `backend/tests/test_dossiers.py`, `backend/tests/test_requests.py`, `requirements.txt`, `pytest.ini`

### Reuse

- `backend/accounts/permissions.py` — OrganizationMembershipPermission, preserves account scope and object owner checks.
- `backend/accounts/models.py` — existing membership roles; `backend/config/settings.py` — existing session/CSRF/pagination.
- `backend/collection/models.py`, `backend/collection/serializers.py`, `backend/collection/views.py`, `backend/collection/filters.py`, `backend/collection/urls.py` — extend existing collection module.

### Style exemplars

- `backend/collection/models.py`, `backend/collection/migrations/0001_initial.py` native ORM; `backend/collection/serializers.py`, `backend/collection/views.py`, `backend/collection/filters.py`, `backend/collection/urls.py` existing native CRUD.

### Libraries

- Django ORM, migrations, Count/Q, ProtectedError, transaction.atomic, get_object_or_404; DRF ModelViewSet, ModelSerializer, APIException, permissions and pagination; django-filter FilterSet/DjangoFilterBackend.

### Forbidden

- Any path outside Frame, locked tests/holdouts, approved design/backlog, dependencies, framework, CI, settings/auth/database defaults or production database.
- No Submission model, accept/reject/submit route or status-changing request payload; no stored counters, arbitrary filters, separate repository/service, custom auth or tenant IDs from payload. No unrelated P2 refactor.

## Tests

### Locked

- `backend/tests/test_requests.py` — public session API, pending CRUD, tenant/role/CSRF, payload protection, pending policy, derived status counters, nonempty delete and filtering.

Proof of failure: `phase.sh run-tests specs/03-requests.md -- python -m pytest -q -p no:cacheprovider backend/tests specs/01-accounts/holdout specs/02-dossiers/holdout` on fresh disposable PostgreSQL 16.2 at `18c1bb3b3f3f897fdb649dfad7c72262bb82bbc8` → 7 failed (six missing request routes, one missing pure domain module), 17 passed (all prior visible and published holdout cases), 12.22s, clean=true. Separate fresh PostgreSQL holdout via `holdout.sh run` with explicit `-c pytest.ini`: 2 expected failures (missing request routes), digest unchanged. Phase machine accepted tests-locked.

### Proposed by the Executor

| Path | What it covers | Status |
|---|---|---|

### Test change requests

| Test | Reason | Proposal | Decision |
|---|---|---|

## Out of scope

- Submission/version allocation and accept/reject transitions (P4), frontend, actual documents, deployment, auth changes.

## Handoffs

- `docs/handoffs/20270101-2138-03-requests.md` — Advisor: ready for Executor.
- `docs/handoffs/20270101-2142-03-requests.md` — Advisor: publication complete, Executor ready (draft PR #15).

- `docs/handoffs/20270101-2148-03-requests.md` — Executor: candidate ready for independent Reviewer (draft PR #15).

- `docs/handoffs/20270101-2153-03-requests.md` — Reviewer: local approval; publication pending.
