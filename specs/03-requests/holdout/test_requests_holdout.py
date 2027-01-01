"""Independent P3 acceptance; restore unchanged for Reviewer."""
import pytest
from django.apps import apps
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def sign_in(username, django_user_model):
    user = django_user_model.objects.create_user(username=username, password="synthetic-review-password")
    client = APIClient(enforce_csrf_checks=True)
    assert client.get("/api/auth/csrf/").status_code == 200
    assert client.post("/api/auth/login/", {"username": username, "password": "synthetic-review-password"},
                       format="json", HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value).status_code == 200
    client.credentials(HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value)
    return user, client


def root(org):
    return f"/api/organizations/{org.id}/"


def parent(client, org, title):
    result = client.post(root(org) + "dossiers/", {"title": title}, format="json")
    assert result.status_code == 201
    return root(org) + f"dossiers/{result.data['id']}/", result.data['id']


def add(client, path, label):
    response = client.post(path + "requests/", {"label": label}, format="json")
    assert response.status_code == 201
    assert response.data["status"] == "pending"
    return response.data


@pytest.fixture
def world(django_user_model):
    org = apps.get_model("accounts", "Organization")
    membership = apps.get_model("accounts", "Membership")
    a, b = org.objects.create(name="Review East"), org.objects.create(name="Review West")
    u, owner = sign_in("review-owner", django_user_model)
    v, mixed = sign_in("review-mixed", django_user_model)
    membership.objects.create(organization=a, user=u, role="owner")
    membership.objects.create(organization=a, user=v, role="member")
    membership.objects.create(organization=b, user=v, role="owner")
    return a, b, owner, mixed


def test_scope_precedence_and_no_payload_reparenting(world):
    a, b, owner, mixed = world
    pa, aid = parent(owner, a, "Identical")
    pb, bid = parent(mixed, b, "Identical")
    ra = add(owner, pa, "One")
    rb = add(mixed, pb, "One")
    a_detail = root(a) + f"requests/{ra['id']}/"
    guessed = root(b) + f"requests/{ra['id']}/"
    wrong_parent = root(a) + f"dossiers/{bid}/requests/"
    assert mixed.get(a_detail).data == ra
    assert mixed.patch(a_detail, {"label": "No"}, format="json").status_code == 403
    assert mixed.post(wrong_parent, {"label": "No"}, format="json").status_code == 404
    assert mixed.get(guessed).status_code == 404
    assert mixed.delete(guessed).status_code == 404
    for injection in ({"dossier_id": bid}, {"status": "pending"}, {"organization_id": b.id}):
        assert owner.patch(a_detail, {"label": "No", **injection}, format="json").status_code == 400
    assert owner.get(a_detail).data == ra
    assert mixed.get(pb + "requests/?status=pending").data["results"] == [rb]
    assert owner.get(pa + "requests/?status=pending").data["results"] == [ra]
    assert apps.get_model("collection", "DocumentRequest").objects.get(pk=ra["id"]).dossier_id == aid


def test_relational_status_integrity_and_derived_counter_regression(world):
    a, _, owner, _ = world
    path, pk = parent(owner, a, "Mixed states")
    pending = add(owner, path, "Mutable")
    model = apps.get_model("collection", "DocumentRequest")
    for status in ("accepted", "accepted", "submitted", "rejected"):
        model.objects.create(dossier_id=pk, label="Fixture", status=status)
    for fields in ({"label": "", "status": "pending"}, {"label": "Bad", "status": "bogus"}):
        with pytest.raises(IntegrityError), transaction.atomic():
            model.objects.create(dossier_id=pk, **fields)
    assert owner.get(path).data["counters"] == dict(total=5, pending=1, submitted=1, accepted=2, rejected=1)
    assert owner.get(path + "requests/?status=accepted").data["count"] == 2
    for row in model.objects.filter(dossier_id=pk).exclude(status="pending"):
        detail = root(a) + f"requests/{row.id}/"
        assert owner.patch(detail, {"label": "No"}, format="json").status_code == 409
        assert owner.delete(detail).status_code == 409
    assert owner.delete(path).status_code == 409
    assert owner.delete(root(a) + f"requests/{pending['id']}/").status_code == 204
    expected = dict(total=4, pending=0, submitted=1, accepted=2, rejected=1)
    assert owner.get(path).data["counters"] == expected
    assert owner.get(root(a) + "dossiers/").data["results"][0]["counters"] == expected
    assert model.objects.filter(dossier_id=pk).count() == 4
