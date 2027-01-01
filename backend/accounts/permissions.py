from django.shortcuts import get_object_or_404
from rest_framework.permissions import BasePermission, SAFE_METHODS

from .models import Membership


class OrganizationMembershipPermission(BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        view.membership = get_object_or_404(
            Membership, user=request.user, organization_id=view.kwargs["organization_id"]
        )
        if request.method == "POST" and view.action == "create":
            return view.membership.role == Membership.Role.OWNER
        return True

    def has_object_permission(self, request, view, obj):
        return request.method in SAFE_METHODS or view.membership.role == Membership.Role.OWNER
