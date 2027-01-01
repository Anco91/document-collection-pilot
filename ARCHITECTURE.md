# Architecture — Documentary collection
Source of truth: specs/PROJECT_DESIGN.md.

## Stack
- Python 3.12, Django 5.2, DRF, django-filter, drf-spectacular, PostgreSQL, pytest-django.
- React, Vite, TanStack Router and Query, TypeScript, pnpm, shadcn, Tailwind, RHF, Zod, Orval.

## Profile and boundaries
Django modular monolith; pure domain library, REST adapters, no cross-tenant access.
React feature composition, generated API client, no server-authoritative rules in UI.

## Module map
- backend/config/ — Django settings and URL routing.
- backend/accounts/ — identity, organization membership, session endpoints and native admin.
- backend/collection/ — tenant-scoped dossiers and document requests; submissions planned.
- backend/libs/collection_domain/ — pure request mutation policy.
- frontend/ — React SPA (planned).

## Declared folders

## Reuse registry
| Path | Kind | Purpose |
|---|---|---|
| `backend/config/settings.py` | configuration | local-only PostgreSQL bootstrap |
| `backend/accounts/models.py` | ORM | Organization and user membership with relational constraints |
| `backend/accounts/migrations/0001_initial.py` | migration | Initial additive accounts schema |
| `backend/accounts/serializers.py` | REST contracts | Login credentials and membership organization projection |
| `backend/accounts/views.py` | REST adapters | Session lifecycle and membership-scoped pagination |
| `backend/accounts/urls.py` | routes | Accounts API entrypoints |
| `backend/accounts/admin.py` | admin | Native organization and membership administration |
| `backend/accounts/permissions.py` | REST permission | Reusable organization membership scope and owner mutation |
| `backend/collection/models.py` | ORM | Dossier and protected DocumentRequest with label and status constraints |
| `backend/collection/migrations/0001_initial.py` | migration | Initial additive dossier schema |
| `backend/collection/serializers.py` | REST contracts | Strict title/label writes, read-only status and derived counters |
| `backend/collection/filters.py` | filtering | Declared title contains and request status exact filters |
| `backend/collection/views.py` | REST adapters | Native scoped CRUD viewsets, request membership and conflict handling |
| `backend/collection/urls.py` | routes | Nested organization dossier/request list and flat request detail endpoints |
| `backend/collection/migrations/0002_documentrequest.py` | migration | Additive request schema and status constraints |
| `backend/libs/collection_domain/requests.py` | pure domain | Pending-only request mutation predicate |

## House style
| Layer | Exemplar | What it shows |
|---|---|---|
| Configuration | backend/config/settings.py | Django native settings |
| Models | backend/accounts/models.py | Native Django models and constraints |
| Serializers | backend/accounts/serializers.py | Native DRF field declarations |
| Views | backend/accounts/views.py | APIView and ListAPIView with native authentication |
| Routes | backend/accounts/urls.py | Native Django path declarations |
| Admin | backend/accounts/admin.py | Native ModelAdmin registration |
| Migration | backend/accounts/migrations/0001_initial.py | Django-generated schema migration |
| Permission | backend/accounts/permissions.py | Parent membership and object-level owner checks |
| Filtering | backend/collection/filters.py | Native django-filter declaration |
| CRUD | backend/collection/views.py | Scoped native ModelViewSet |
| Pure domain | backend/libs/collection_domain/requests.py | Framework-independent status predicate |

## Libraries
| Need | Library |
|---|---|
| ORM/auth/session | Django |
| REST and filtering | DRF, django-filter |
| API schema/client | drf-spectacular, Orval |
| Tests | pytest, pytest-django |
| PostgreSQL adapter | psycopg |

## Decisions
| Date | Decision | Reason |
|---|---|---|
| P0 | Native Django apps, thin CRUD, pure domain libs | Avoid redundant abstractions |
| P0 | Real PostgreSQL, external oracle | Exercise transaction semantics and regressions |
