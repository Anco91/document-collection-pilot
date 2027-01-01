from django_filters import FilterSet

from .models import DocumentRequest, Dossier


class DossierFilter(FilterSet):
    class Meta:
        model = Dossier
        fields = {"title": ["contains"]}


class DocumentRequestFilter(FilterSet):
    class Meta:
        model = DocumentRequest
        fields = ["status"]
