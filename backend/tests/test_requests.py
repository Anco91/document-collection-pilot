"""P3 acceptance through authenticated REST journeys and real PostgreSQL."""
import pytest
from django.apps import apps
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db
PASSWORD = "synthetic-requests-password"
ZERO = dict(total=0, pending=0, submitted=0, accepted=0, rejected=0)


def dossier_url(org, dossier=None):
    root = f"/api/organizations/{org}/dossiers/"
    return root if dossier is None else f"{root}{dossier}/"


def requests_url(org, dossier):
    return f"{dossier_url(org, dossier)}requests/"


def request_url(org, request):
    return f"/api/organizations/{org}/requests/{request}/"


def session(user):
    client = APIClient(enforce_csrf_checks=True)
    assert client.get("/api/auth/csrf/").status_code == 200
    assert client.post("/api/auth/login/", {"username": user.username, "password": PASSWORD},
                       format="json", HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value).status_code == 200
    client.credentials(HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value)
    return client


@pytest.fixture
def actors(django_user_model):
    org = apps.get_model("accounts", "Organization")
    membership = apps.get_model("accounts", "Membership")
    a, b = org.objects.create(name="Requests A"), org.objects.create(name="Requests B")
    alice, bob, reader = [django_user_model.objects.create_user(username=f"requests-{name}", password=PASSWORD)
                          for name in ("alice", "bob", "reader")]
    for tenant, user, role in ((a, alice, "owner"), (b, bob, "owner"), (a, reader, "member"), (b, reader, "owner")):
        membership.objects.create(organization=tenant, user=user, role=role)
    return a.id, b.id, session(alice), session(bob), session(reader)


def dossier(client, org, title="Documents"):
    response = client.post(dossier_url(org), {"title": title}, format="json")
    assert response.status_code == 201
    assert response.data["counters"] == ZERO
    return response.data["id"]


def create(client, org, parent, label="Passport"):
    response = client.post(requests_url(org, parent), {"label": label}, format="json")
    assert response.status_code == 201
    record = response.data
    assert type(record["id"]) is int and record["id"] > 0
    assert record == {"id": record["id"], "label": label, "status": "pending"}
    return record


def counters(client, org, parent, expected):
    detail = client.get(dossier_url(org, parent))
    listing = client.get(dossier_url(org))
    assert detail.status_code == listing.status_code == 200
    assert detail.data["counters"] == expected
    assert next(item for item in listing.data["results"] if item["id"] == parent) == detail.data


def test_pending_owner_crud_updates_dossier_and_protects_nonempty_parent(actors):
    a, _, alice, _, reader = actors
    parent = dossier(alice, a)
    nested = requests_url(a, parent)
    initial = alice.get(nested)
    assert initial.status_code == 200 and initial.data["count"] == 0
    record = create(alice, a, parent)
    path = request_url(a, record["id"])
    model = apps.get_model("collection", "DocumentRequest")
    stored = model.objects.get(pk=record["id"])
    assert (stored.dossier_id, stored.label, stored.status) == (parent, "Passport", "pending")
    assert alice.get(path).data == record
    assert alice.get(nested).data["results"] == [record]
    assert reader.get(path).data == record
    counters(alice, a, parent, {**ZERO, "total": 1, "pending": 1})
    updated = {**record, "label": "Proof of address"}
    response = alice.patch(path, {"label": updated["label"]}, format="json")
    assert response.status_code == 200 and response.data == updated
    assert alice.get(path).data == updated
    assert alice.get(nested).data["results"] == [updated]
    stored.refresh_from_db()
    assert stored.label == updated["label"] and stored.status == "pending"
    assert alice.delete(dossier_url(a, parent)).status_code == 409
    assert alice.get(path).data == updated
    counters(alice, a, parent, {**ZERO, "total": 1, "pending": 1})
    assert alice.delete(path).status_code == 204
    assert alice.get(path).status_code == 404
    assert alice.get(nested).data["count"] == 0 and not model.objects.filter(pk=record["id"]).exists()
    counters(alice, a, parent, ZERO)
    assert alice.delete(dossier_url(a, parent)).status_code == 204
    assert alice.get(nested).status_code == 404


def test_foreign_parents_guessed_requests_and_per_tenant_roles(actors):
    a, b, alice, bob, reader = actors
    pa, pb = dossier(alice, a), dossier(bob, b)
    record = create(alice, a, pa)
    foreign = create(bob, b, pb)
    for client, org, parent in ((bob, a, pa), (bob, b, pa), (alice, a, pb), (reader, a, pb), (alice, a, pa + pb + 9999)):
        assert client.get(requests_url(org, parent)).status_code == 404
        assert client.post(requests_url(org, parent), {"label": "Intrusion"}, format="json").status_code == 404
    for client, org, pk in ((bob, a, record["id"]), (bob, b, record["id"]),
                            (alice, a, foreign["id"]), (reader, a, foreign["id"]),
                            (alice, a, record["id"] + foreign["id"] + 9999)):
        path = request_url(org, pk)
        assert client.get(path).status_code == 404
        assert client.patch(path, {"label": "Intrusion"}, format="json").status_code == 404
        assert client.delete(path).status_code == 404
    path = request_url(a, record["id"])
    assert reader.get(path).data == record
    assert reader.get(requests_url(a, pa)).data["results"] == [record]
    assert reader.post(requests_url(a, pa), {"label": "Forbidden"}, format="json").status_code == 403
    assert reader.patch(path, {"label": "Forbidden"}, format="json").status_code == 403
    assert reader.delete(path).status_code == 403
    assert create(reader, b, pb, "Owner in B")["status"] == "pending"
    assert alice.get(path).data == record
    assert alice.get(requests_url(a, pa)).data["count"] == 1
    assert bob.get(request_url(b, foreign["id"])).data == foreign


def test_anonymous_logout_and_invalid_csrf_leave_requests_unchanged(actors):
    a, _, alice, _, _ = actors
    parent = dossier(alice, a)
    record = create(alice, a, parent)
    nested, path = requests_url(a, parent), request_url(a, record["id"])
    anonymous = APIClient(enforce_csrf_checks=True)
    for method, url, payload in (("get", nested, None), ("get", path, None), ("post", nested, {"label": "No"}),
                                 ("patch", path, {"label": "No"}), ("delete", path, None)):
        kwargs = {} if payload is None else {"data": payload, "format": "json"}
        assert getattr(anonymous, method)(url, **kwargs).status_code in (401, 403)
    token = alice.cookies["csrftoken"].value
    for credentials in ({}, {"HTTP_X_CSRFTOKEN": "x" * 32 if token != "x" * 32 else "y" * 32}):
        alice.credentials(**credentials)
        assert alice.post(nested, {"label": "No"}, format="json").status_code == 403
        assert alice.patch(path, {"label": "No"}, format="json").status_code == 403
        assert alice.delete(path).status_code == 403
    assert alice.get(path).data == record
    assert alice.get(nested).data["count"] == 1
    alice.credentials(HTTP_X_CSRFTOKEN=token)
    assert alice.post("/api/auth/logout/", {}, format="json").status_code == 204
    assert alice.get(path).status_code in (401, 403)
    assert alice.delete(path).status_code in (401, 403)


def test_invalid_labels_and_protected_fields_do_not_mutate(actors):
    a, b, alice, bob, _ = actors
    parent, foreign = dossier(alice, a), dossier(bob, b)
    record = create(alice, a, parent, "Keep")
    nested, path = requests_url(a, parent), request_url(a, record["id"])
    for payload in ({}, {"label": ""}, {"label": "  "}, {"label": None}, {"label": "x" * 256}):
        assert alice.post(nested, payload, format="json").status_code == 400
    for label in ("", "  ", None, "x" * 256):
        assert alice.patch(path, {"label": label}, format="json").status_code == 400
    for key, value in (("id", 999), ("status", "accepted"), ("organization", b), ("organization_id", b),
                       ("dossier", foreign), ("dossier_id", foreign), ("counters", {"total": 99}), ("unknown", True)):
        payload = {"label": "Override", key: value}
        assert alice.post(nested, payload, format="json").status_code == 400
        assert alice.patch(path, payload, format="json").status_code == 400
    assert alice.get(path).data == record
    assert alice.get(nested).data["results"] == [record]
    assert apps.get_model("collection", "DocumentRequest").objects.count() == 1
    counters(alice, a, parent, {**ZERO, "total": 1, "pending": 1})


def test_nonpending_mutations_conflict_and_counters_include_all_statuses(actors):
    a, b, alice, bob, reader = actors
    parent, other, foreign = dossier(alice, a), dossier(alice, a, "Other"), dossier(bob, b)
    pending = create(alice, a, parent)
    model = apps.get_model("collection", "DocumentRequest")
    # P4 owns transitions. Seed persisted nonpending fixtures without adding a test-only API.
    for status in ("submitted", "accepted", "rejected"):
        row = model.objects.create(dossier_id=parent, label=status, status=status)
        path = request_url(a, row.id)
        expected = {"id": row.id, "label": status, "status": status}
        assert reader.get(path).data == expected
        assert alice.patch(path, {"label": "No"}, format="json").status_code == 409
        assert alice.delete(path).status_code == 409
        row.refresh_from_db()
        assert (row.label, row.status) == (status, status)
        assert alice.get(path).data == expected
    model.objects.create(dossier_id=other, label="Other", status="accepted")
    model.objects.create(dossier_id=foreign, label="Foreign", status="rejected")
    expected = dict(total=4, pending=1, submitted=1, accepted=1, rejected=1)
    counters(alice, a, parent, expected)
    counters(reader, a, parent, expected)
    counters(alice, a, other, {**ZERO, "total": 1, "accepted": 1})
    counters(bob, b, foreign, {**ZERO, "total": 1, "rejected": 1})
    assert alice.delete(request_url(a, pending["id"])).status_code == 204
    counters(alice, a, parent, {**expected, "total": 3, "pending": 0})
    assert alice.delete(dossier_url(a, parent)).status_code == 409
    assert model.objects.filter(dossier_id=parent).count() == 3


def test_status_filter_and_pagination_never_escape_dossier_or_tenant(actors):
    a, b, alice, bob, _ = actors
    parent, other, foreign = dossier(alice, a), dossier(alice, a, "Other"), dossier(bob, b)
    pending = [create(alice, a, parent, f"Pending {i:02}") for i in range(21)]
    unrelated = create(alice, a, other)
    external = create(bob, b, foreign)
    model = apps.get_model("collection", "DocumentRequest")
    accepted = model.objects.create(dossier_id=parent, label="Accepted", status="accepted")
    nested = requests_url(a, parent)
    for page, expected in ((1, pending[:20]), (2, pending[20:])):
        result = alice.get(nested, {"status": "pending", "page": page})
        assert result.status_code == 200 and result.data["count"] == 21 and result.data["results"] == expected
    assert alice.get(nested, {"status": "accepted"}).data["results"] == [{"id": accepted.id, "label": "Accepted", "status": "accepted"}]
    assert alice.get(nested, {"status": "unknown"}).status_code == 400
    unfiltered = alice.get(nested, {"dossier_id": other, "organization_id": b, "label": "impossible"})
    assert unfiltered.status_code == 200 and unfiltered.data["count"] == 22
    assert unrelated not in unfiltered.data["results"] and external not in unfiltered.data["results"]
    assert bob.get(requests_url(b, parent), {"status": "pending"}).status_code == 404


def test_pending_policy_is_pure_and_denies_other_states():
    from libs.collection_domain.requests import can_modify_request

    assert can_modify_request("pending") is True
    for status in ("submitted", "accepted", "rejected", "unknown", ""):
        assert can_modify_request(status) is False
