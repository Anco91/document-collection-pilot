from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets
from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAuthenticated

from accounts.permissions import OrganizationMembershipPermission
from libs.collection_domain.requests import can_modify_request

from .filters import DocumentRequestFilter, DossierFilter
from .models import DocumentRequest, Dossier
from .serializers import DocumentRequestSerializer, DossierSerializer


class Conflict(APIException):
    status_code = 409
    default_detail = "The resource cannot be modified in its current state."
    default_code = "conflict"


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


    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError as exc:
            raise Conflict("The dossier is not empty.") from exc


class RequestMembershipPermission(OrganizationMembershipPermission):
    def has_permission(self, request, view):
        permitted = super().has_permission(request, view)
        if hasattr(view, "membership") and "dossier_id" in view.kwargs:
            view.get_dossier()
        return permitted


class DocumentRequestViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentRequestSerializer
    permission_classes = [IsAuthenticated, RequestMembershipPermission]
    filter_backends = [DjangoFilterBackend]
    filterset_class = DocumentRequestFilter
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_dossier(self):
        return get_object_or_404(
            Dossier, pk=self.kwargs["dossier_id"], organization_id=self.membership.organization_id
        )

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return DocumentRequest.objects.none()
        queryset = DocumentRequest.objects.filter(dossier__organization_id=self.membership.organization_id)
        if "dossier_id" in self.kwargs:
            queryset = queryset.filter(dossier_id=self.get_dossier().pk)
        if self.action in ("partial_update", "destroy"):
            queryset = queryset.select_for_update()
        return queryset.order_by("id")

    def perform_create(self, serializer):
        serializer.save(dossier=self.get_dossier())

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)

    def perform_update(self, serializer):
        if not can_modify_request(serializer.instance.status):
            raise Conflict()
        super().perform_update(serializer)

    def perform_destroy(self, instance):
        if not can_modify_request(instance.status):
            raise Conflict()
        super().perform_destroy(instance)
