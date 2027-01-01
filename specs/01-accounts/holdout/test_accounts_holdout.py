"""Independent acceptance checks for the sealed accounts contract."""
import pytest
from django.apps import apps
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def sign_in(client, username, password):
    assert client.get('/api/auth/csrf/').status_code == 200
    token = client.cookies['csrftoken'].value
    assert client.post('/api/auth/login/', {'username': username, 'password': password},
                       format='json', HTTP_X_CSRFTOKEN=token).status_code == 200


def test_membership_revocation_is_observed_during_existing_session(django_user_model):
    password = 'holdout-synthetic-only'
    user = django_user_model.objects.create_user(username='holdout-member', password=password)
    other = django_user_model.objects.create_user(username='holdout-other', password=password)
    orgs = apps.get_model('accounts', 'Organization')
    memberships = apps.get_model('accounts', 'Membership')
    allowed = orgs.objects.create(name='Holdout same name')
    forbidden = orgs.objects.create(name='Holdout same name')
    membership = memberships.objects.create(organization=allowed, user=user, role='member')
    memberships.objects.create(organization=forbidden, user=other, role='owner')
    client = APIClient(enforce_csrf_checks=True)
    sign_in(client, user.username, password)
    url = '/api/organizations/'
    response = client.get(url)
    assert response.status_code == 200
    assert response.data['count'] == 1
    assert response.data['results'] == [{'id': allowed.id, 'name': allowed.name, 'role': 'member'}]
    membership.delete()
    response = client.get(url)
    assert response.status_code == 200
    assert response.data['count'] == 0
    assert response.data['results'] == []


def test_csrf_from_unrelated_browser_cannot_authorize_login(django_user_model):
    password = 'holdout-synthetic-only'
    user = django_user_model.objects.create_user(username='holdout-login', password=password)
    first = APIClient(enforce_csrf_checks=True)
    second = APIClient(enforce_csrf_checks=True)
    for client in (first, second):
        assert client.get('/api/auth/csrf/').status_code == 200
    assert first.cookies['csrftoken'].value != second.cookies['csrftoken'].value
    result = first.post('/api/auth/login/', {'username': user.username, 'password': password},
                        format='json', HTTP_X_CSRFTOKEN=second.cookies['csrftoken'].value)
    assert result.status_code == 403
    assert first.get('/api/organizations/').status_code in (401, 403)
    sign_in(first, user.username, password)
    assert first.get('/api/organizations/').status_code == 200
