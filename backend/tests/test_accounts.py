"""Accounts acceptance scenarios through real session-authenticated public endpoints."""
import pytest
from django.apps import apps
from django.contrib.sessions.models import Session
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db

CSRF = "/api/auth/csrf/"
LOGIN = "/api/auth/login/"
LOGOUT = "/api/auth/logout/"
ORGANIZATIONS = "/api/organizations/"
PASSWORD = "synthetic-pilot-password"


@pytest.fixture
def users(django_user_model):
    return (
        django_user_model.objects.create_user(username="pilot-alice", password=PASSWORD),
        django_user_model.objects.create_user(username="pilot-bob", password=PASSWORD),
    )


def csrf_token(client):
    assert client.get(CSRF).status_code == 200
    assert "csrftoken" in client.cookies
    return client.cookies["csrftoken"].value


def wrong_token(token):
    return ("a" if token[0] != "a" else "b") + token[1:]


def login(client, user):
    token = csrf_token(client)
    response = client.post(
        LOGIN,
        {"username": user.username, "password": PASSWORD},
        format="json",
        HTTP_X_CSRFTOKEN=token,
    )
    assert response.status_code == 200


def make_membership(user, name, role):
    organization = apps.get_model("accounts", "Organization").objects.create(name=name)
    apps.get_model("accounts", "Membership").objects.create(
        organization=organization, user=user, role=role
    )
    return organization


def test_session_login_requires_csrf_and_rotates_session(users):
    alice, _ = users
    client = APIClient(enforce_csrf_checks=True)
    assert client.get(ORGANIZATIONS).status_code in (401, 403)

    anonymous_session = client.session
    anonymous_session["synthetic_marker"] = "before-login"
    anonymous_session.save()
    old_session_key = anonymous_session.session_key
    old_csrf = csrf_token(client)
    credentials = {"username": alice.username, "password": PASSWORD}

    assert client.post(LOGIN, credentials, format="json").status_code == 403
    assert client.post(
        LOGIN, credentials, format="json", HTTP_X_CSRFTOKEN=wrong_token(old_csrf)
    ).status_code == 403
    assert client.get(ORGANIZATIONS).status_code in (401, 403)

    invalid = client.post(
        LOGIN,
        {"username": alice.username, "password": "invalid"},
        format="json",
        HTTP_X_CSRFTOKEN=old_csrf,
    )
    assert invalid.status_code in (400, 401)
    assert client.get(ORGANIZATIONS).status_code in (401, 403)

    valid = client.post(LOGIN, credentials, format="json", HTTP_X_CSRFTOKEN=old_csrf)
    assert valid.status_code == 200
    assert client.session.session_key != old_session_key
    assert not Session.objects.filter(session_key=old_session_key).exists()
    assert client.cookies["csrftoken"].value != old_csrf
    assert client.get(ORGANIZATIONS).status_code == 200


def test_logout_requires_csrf_and_invalidates_session(users):
    alice, _ = users
    client = APIClient(enforce_csrf_checks=True)
    login(client, alice)
    session_key = client.session.session_key

    token = client.cookies["csrftoken"].value
    assert client.post(LOGOUT, {}, format="json").status_code == 403
    assert client.post(
        LOGOUT, {}, format="json", HTTP_X_CSRFTOKEN=wrong_token(token)
    ).status_code == 403
    assert client.get(ORGANIZATIONS).status_code == 200

    assert client.post(
        LOGOUT, {}, format="json", HTTP_X_CSRFTOKEN=token
    ).status_code == 204
    assert not Session.objects.filter(session_key=session_key).exists()
    assert client.get(ORGANIZATIONS).status_code in (401, 403)


def test_organization_lists_are_scoped_paginated_and_role_specific(users):
    alice, bob = users
    shared = make_membership(alice, "Shared synthetic organization", "owner")
    membership = apps.get_model("accounts", "Membership")
    membership.objects.create(organization=shared, user=bob, role="member")
    alice_only = [
        make_membership(alice, f"Alice synthetic {i}", "member") for i in range(20)
    ]
    foreign = make_membership(bob, "Bob synthetic organization", "owner")

    alice_client = APIClient(enforce_csrf_checks=True)
    login(alice_client, alice)
    first = alice_client.get(ORGANIZATIONS)
    second = alice_client.get(ORGANIZATIONS, {"page": 2})
    assert first.status_code == second.status_code == 200
    assert first.data["count"] == second.data["count"] == 21
    assert len(first.data["results"]) == 20
    assert len(second.data["results"]) == 1
    rows = first.data["results"] + second.data["results"]
    assert rows == [
        {"id": shared.id, "name": shared.name, "role": "owner"},
        *[
            {"id": org.id, "name": org.name, "role": "member"}
            for org in alice_only
        ],
    ]
    assert foreign.id not in {row["id"] for row in rows}

    bob_client = APIClient(enforce_csrf_checks=True)
    login(bob_client, bob)
    response = bob_client.get(ORGANIZATIONS)
    assert response.status_code == 200
    assert response.data["count"] == 2
    assert response.data["results"] == [
        {"id": shared.id, "name": shared.name, "role": "member"},
        {"id": foreign.id, "name": foreign.name, "role": "owner"},
    ]


def test_user_without_memberships_sees_empty_list(users):
    alice, bob = users
    make_membership(bob, "Foreign synthetic organization", "owner")
    client = APIClient(enforce_csrf_checks=True)
    login(client, alice)
    response = client.get(ORGANIZATIONS)
    assert response.status_code == 200
    assert response.data["count"] == 0
    assert response.data["results"] == []


def test_membership_database_rejects_duplicate_and_invalid_role(users):
    alice, bob = users
    organization = make_membership(alice, "Synthetic organization", "owner")
    membership = apps.get_model("accounts", "Membership")

    with pytest.raises(IntegrityError), transaction.atomic():
        membership.objects.create(organization=organization, user=alice, role="member")
    with pytest.raises(IntegrityError), transaction.atomic():
        membership.objects.create(organization=organization, user=bob, role="other")

    assert membership.objects.filter(organization=organization).count() == 1
    assert membership.objects.get(organization=organization, user=alice).role == "owner"


def test_staff_admin_and_nonstaff_denial(django_user_model, users):
    alice, _ = users
    staff = django_user_model.objects.create_superuser(
        username="pilot-admin", password=PASSWORD, email="pilot@example.invalid"
    )
    paths = ("/admin/accounts/organization/", "/admin/accounts/membership/")

    staff_client = APIClient(enforce_csrf_checks=True)
    login(staff_client, staff)
    for path in paths:
        assert staff_client.get(path).status_code == 200

    ordinary = APIClient(enforce_csrf_checks=True)
    login(ordinary, alice)
    for path in paths:
        assert ordinary.get(path).status_code in (302, 403)
