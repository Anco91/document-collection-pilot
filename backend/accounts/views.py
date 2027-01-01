from django.contrib.auth import authenticate, login, logout
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Membership
from .serializers import LoginSerializer, MembershipOrganizationSerializer


class CsrfView(APIView):
    permission_classes = [AllowAny]

    @method_decorator(ensure_csrf_cookie)
    def get(self, request):
        return Response()


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(request, **serializer.validated_data)
        if user is None:
            return Response({"detail": "Invalid credentials."}, status=status.HTTP_400_BAD_REQUEST)

        old_session_key = request.session.session_key
        login(request, user)
        if old_session_key is not None and request.session.session_key == old_session_key:
            request.session.cycle_key()
        return Response()


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class OrganizationListView(generics.ListAPIView):
    serializer_class = MembershipOrganizationSerializer

    def get_queryset(self):
        return Membership.objects.filter(user=self.request.user).select_related(
            "organization"
        ).order_by("organization_id")
