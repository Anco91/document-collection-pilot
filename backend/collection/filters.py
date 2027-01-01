from django_filters import FilterSet

from .models import Dossier


class DossierFilter(FilterSet):
    class Meta:
        model = Dossier
        fields = {"title": ["contains"]}
