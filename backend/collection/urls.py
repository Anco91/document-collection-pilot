from django.urls import path

from .views import DossierViewSet

urlpatterns = [
    path("organizations/<int:organization_id>/dossiers/",
         DossierViewSet.as_view({"get": "list", "post": "create"})),
    path("organizations/<int:organization_id>/dossiers/<int:pk>/",
         DossierViewSet.as_view({"get": "retrieve", "patch": "partial_update", "delete": "destroy"})),
]
