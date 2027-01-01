import pytest
from django.apps import apps
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db
PASSWORD = 'synthetic-holdout-dossiers'


def signed(user):
    c = APIClient(enforce_csrf_checks=True)
    assert c.get('/api/auth/csrf/').status_code == 200
    assert c.post('/api/auth/login/', {'username': user.username, 'password': PASSWORD}, format='json', HTTP_X_CSRFTOKEN=c.cookies['csrftoken'].value).status_code == 200
    c.credentials(HTTP_X_CSRFTOKEN=c.cookies['csrftoken'].value)
    return c


def base(org):
    return f'/api/organizations/{org.pk}/dossiers/'


def test_role_is_per_organization_not_global(django_user_model):
    org = apps.get_model('accounts', 'Organization')
    membership = apps.get_model('accounts', 'Membership')
    a, b = [org.objects.create(name=name) for name in ('Holdout A', 'Holdout B')]
    actor, other = [django_user_model.objects.create_user(username=name, password=PASSWORD) for name in ('holdout-mixed', 'holdout-other')]
    membership.objects.create(organization=a, user=actor, role='owner')
    membership.objects.create(organization=b, user=actor, role='member')
    membership.objects.create(organization=b, user=other, role='owner')
    c, d = signed(actor), signed(other)
    ra = c.post(base(a), {'title': 'Shared title'}, format='json')
    rb = d.post(base(b), {'title': 'Shared title'}, format='json')
    assert ra.status_code == rb.status_code == 201
    assert c.get(base(b), {'title__contains': 'Shared'}).data['results'] == [rb.data]
    assert c.patch(f'{base(b)}{rb.data["id"]}/', {'title': 'Forbidden'}, format='json').status_code == 403
    assert c.delete(f'{base(b)}{rb.data["id"]}/').status_code == 403
    assert c.get(f'{base(a)}{rb.data["id"]}/').status_code == 404
    assert c.patch(f'{base(a)}{rb.data["id"]}/', {'title': 'Foreign'}, format='json').status_code == 404
    assert d.get(f'{base(b)}{rb.data["id"]}/').data == rb.data
    assert c.delete(f'{base(a)}{ra.data["id"]}/').status_code == 204
    assert c.get(base(a)).data['count'] == 0
    assert c.get(base(b)).data['count'] == 1


def test_membership_revocation_immediately_removes_existing_session_access(django_user_model):
    org = apps.get_model('accounts', 'Organization').objects.create(name='Holdout revoke')
    user = django_user_model.objects.create_user(username='holdout-revoke', password=PASSWORD)
    link = apps.get_model('accounts', 'Membership').objects.create(organization=org, user=user, role='owner')
    c = signed(user)
    r = c.post(base(org), {'title': 'Persisted'}, format='json')
    assert r.status_code == 201
    path = f'{base(org)}{r.data["id"]}/'
    link.delete()
    assert c.get('/api/organizations/').data['count'] == 0
    assert c.get(base(org)).status_code == 404
    assert c.get(path).status_code == 404
    assert c.delete(path).status_code == 404
    assert c.post(base(org), {'title': 'Denied'}, format='json').status_code == 404
    assert apps.get_model('collection', 'Dossier').objects.get(pk=r.data['id']).title == 'Persisted'
