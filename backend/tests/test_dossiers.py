"""Dossier acceptance via real session-authenticated endpoints and PostgreSQL."""
import pytest
from django.apps import apps
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db
PASSWORD = "synthetic-dossiers-password"
ZERO = dict(total=0, pending=0, submitted=0, accepted=0, rejected=0)


def url(org, dossier=None):
    root = f"/api/organizations/{org}/dossiers/"
    return root if dossier is None else f"{root}{dossier}/"


def client_for(user):
    client = APIClient(enforce_csrf_checks=True)
    assert client.get("/api/auth/csrf/").status_code == 200
    token = client.cookies["csrftoken"].value
    assert client.post("/api/auth/login/", {"username": user.username, "password": PASSWORD},
                       format="json", HTTP_X_CSRFTOKEN=token).status_code == 200
    client.credentials(HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value)
    return client


@pytest.fixture
def actors(django_user_model):
    organization = apps.get_model("accounts", "Organization")
    membership = apps.get_model("accounts", "Membership")
    a = organization.objects.create(name="Tenant A")
    b = organization.objects.create(name="Tenant B")
    owner_a = django_user_model.objects.create_user(username="dossier-owner-a", password=PASSWORD)
    owner_b = django_user_model.objects.create_user(username="dossier-owner-b", password=PASSWORD)
    member = django_user_model.objects.create_user(username="dossier-member", password=PASSWORD)
    membership.objects.create(organization=a, user=owner_a, role="owner")
    membership.objects.create(organization=b, user=owner_b, role="owner")
    membership.objects.create(organization=a, user=member, role="member")
    return a, b, owner_a, owner_b, member


def create(client, org, title):
    response = client.post(url(org), {"title": title}, format="json")
    assert response.status_code == 201
    assert response.data == {"id": response.data["id"], "title": title, "counters": ZERO}
    assert isinstance(response.data["id"], int) and response.data["id"] > 0
    return response.data


def test_owner_crud_persists_title_and_list_detail_agree(actors):
    a, _, owner, _, _ = actors
    client = client_for(owner)
    assert client.get(url(a.id)).status_code == 200
    assert client.get(url(a.id)).data["count"] == 0
    record = create(client, a.id, "Alpha")
    path = url(a.id, record["id"])
    dossier = apps.get_model("collection", "Dossier")
    stored = dossier.objects.get(pk=record["id"])
    assert stored.organization_id == a.id and stored.title == "Alpha" and stored.created_at is not None
    assert client.get(path).data == record
    assert client.get(url(a.id)).data["results"] == [record]
    response = client.patch(path, {"title": "Renamed"}, format="json")
    assert response.status_code == 200
    updated = {**record, "title": "Renamed"}
    assert response.data == updated
    assert client.get(path).data == updated
    assert client.get(url(a.id)).data["results"] == [updated]
    stored.refresh_from_db()
    assert stored.title == "Renamed" and stored.organization_id == a.id
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404
    assert client.get(url(a.id)).data["count"] == 0
    assert not dossier.objects.filter(pk=record["id"]).exists()


def test_foreign_parent_and_guessed_child_never_disclose_or_mutate(actors):
    a, b, owner_a, owner_b, _ = actors
    alice, bob = client_for(owner_a), client_for(owner_b)
    record = create(alice, a.id, "Private")
    assert bob.get(url(b.id)).data["count"] == 0
    assert bob.get(url(a.id)).status_code == 404
    assert bob.post(url(a.id), {"title": "Intrusion"}, format="json").status_code == 404
    for org in (a.id, b.id):
        path = url(org, record["id"])
        assert bob.get(path).status_code == 404
        assert bob.patch(path, {"title": "Intrusion"}, format="json").status_code == 404
        assert bob.delete(path).status_code == 404
    unknown_org = max(a.id, b.id) + 9999
    assert bob.get(url(unknown_org)).status_code == 404
    assert alice.get(url(a.id, record["id"])).data == record
    assert alice.get(url(a.id)).data["count"] == 1
    assert alice.get(url(a.id, record["id"] + 9999)).status_code == 404


def test_member_reads_but_cannot_create_rename_or_delete(actors):
    a, _, owner, _, member = actors
    alice, reader = client_for(owner), client_for(member)
    record = create(alice, a.id, "Read only")
    path = url(a.id, record["id"])
    assert reader.get(url(a.id)).status_code == reader.get(path).status_code == 200
    assert reader.get(url(a.id)).data["results"] == [record]
    assert reader.get(path).data == record
    assert reader.post(url(a.id), {"title": "Forbidden"}, format="json").status_code == 403
    assert reader.patch(path, {"title": "Forbidden"}, format="json").status_code == 403
    assert reader.delete(path).status_code == 403
    assert alice.get(path).data == record
    assert alice.get(url(a.id)).data["count"] == 1


def test_anonymous_logout_and_invalid_csrf_cannot_write(actors):
    a, _, owner, _, _ = actors
    client = client_for(owner)
    record = create(client, a.id, "Unchanged")
    path = url(a.id, record["id"])
    anonymous = APIClient(enforce_csrf_checks=True)
    assert anonymous.get(url(a.id)).status_code in (401, 403)
    assert anonymous.post(url(a.id), {"title": "No"}, format="json").status_code in (401, 403)
    token = client.cookies["csrftoken"].value
    for credentials in ({}, {"HTTP_X_CSRFTOKEN": "a" * 32 if token != "a" * 32 else "b" * 32}):
        client.credentials(**credentials)
        assert client.post(url(a.id), {"title": "No"}, format="json").status_code == 403
        assert client.patch(path, {"title": "No"}, format="json").status_code == 403
        assert client.delete(path).status_code == 403
    assert client.get(path).data == record
    client.credentials(HTTP_X_CSRFTOKEN=token)
    assert client.post("/api/auth/logout/", {}, format="json").status_code == 204
    assert client.get(path).status_code in (401, 403)
    assert client.delete(path).status_code in (401, 403)


def test_invalid_title_and_protected_fields_have_no_side_effect(actors):
    a, b, owner, _, _ = actors
    client = client_for(owner)
    record = create(client, a.id, "Keep")
    path = url(a.id, record["id"])
    for payload in ({}, {"title": ""}, {"title": "  "}, {"title": None}, {"title": "x" * 256}):
        assert client.post(url(a.id), payload, format="json").status_code == 400
    for title in ("", "  ", None, "x" * 256):
        assert client.patch(path, {"title": title}, format="json").status_code == 400
    for key, value in (("id", 999), ("organization", b.id), ("organization_id", b.id),
                       ("counters", {"total": 999}), ("status", "accepted"), ("dossier", 1),
                       ("unknown", True)):
        data = {"title": "Override", key: value}
        assert client.post(url(a.id), data, format="json").status_code == 400
        assert client.patch(path, data, format="json").status_code == 400
    assert client.get(path).data == record
    assert client.get(url(a.id)).data["count"] == 1
    assert apps.get_model("collection", "Dossier").objects.count() == 1


def test_filter_pagination_are_tenant_scoped_and_stably_ordered(actors):
    a, b, owner_a, owner_b, _ = actors
    alice, bob = client_for(owner_a), client_for(owner_b)
    local = [create(alice, a.id, f"Match {i:02}") for i in range(21)]
    unrelated = create(alice, a.id, "Other")
    foreign = create(bob, b.id, "Match foreign")
    for page, expected in ((1, local[:20]), (2, local[20:])):
        response = alice.get(url(a.id), {"title__contains": "Match", "page": page})
        assert response.status_code == 200
        assert response.data["count"] == 21
        assert response.data["results"] == expected
    assert alice.get(url(a.id), {"title__contains": "match"}).data["count"] == 0
    assert alice.get(url(a.id), {"title__contains": "Other"}).data["results"] == [unrelated]
    assert bob.get(url(b.id), {"title__contains": "Match"}).data["results"] == [foreign]
    assert bob.get(url(a.id), {"title__contains": "Match"}).status_code == 404
    unfiltered = alice.get(url(a.id), {"organization_id": b.id})
    assert unfiltered.status_code == 200
    assert unfiltered.data["count"] == 22
    assert foreign not in unfiltered.data["results"]
