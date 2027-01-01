from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from accounts.permissions import OrganizationMembershipPermission

from .filters import DossierFilter
from .models import Dossier
from .serializers import DossierSerializer


class DossierViewSet(viewsets.ModelViewSet):
    serializer_class = DossierSerializer
    permission_classes = [IsAuthenticated, OrganizationMembershipPermission]
    filter_backends = [DjangoFilterBackend]
    filterset_class = DossierFilter
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Dossier.objects.none()
        return Dossier.objects.filter(organization_id=self.membership.organization_id).order_by("id")

    def perform_create(self, serializer):
        serializer.save(organization=self.membership.organization)
