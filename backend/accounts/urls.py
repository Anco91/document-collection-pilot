from django.urls import path

from .views import CsrfView, LoginView, LogoutView, OrganizationListView

urlpatterns = [
    path("auth/csrf/", CsrfView.as_view()),
    path("auth/login/", LoginView.as_view()),
    path("auth/logout/", LogoutView.as_view()),
    path("organizations/", OrganizationListView.as_view()),
]
