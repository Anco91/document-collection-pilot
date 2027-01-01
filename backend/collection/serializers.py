from collections.abc import Mapping

from django.db.models import Count, Q
from rest_framework import serializers

from .models import DocumentRequest, Dossier


class DossierSerializer(serializers.ModelSerializer):
    counters = serializers.SerializerMethodField()

    class Meta:
        model = Dossier
        fields = ["id", "title", "counters"]
        read_only_fields = ["id", "counters"]

    def get_counters(self, obj) -> dict[str, int]:
        return obj.requests.aggregate(
            total=Count("id"),
            pending=Count("id", filter=Q(status="pending")),
            submitted=Count("id", filter=Q(status="submitted")),
            accepted=Count("id", filter=Q(status="accepted")),
            rejected=Count("id", filter=Q(status="rejected")),
        )

    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            unknown = set(data) - {"title"}
            if unknown:
                raise serializers.ValidationError({key: "This field is not writable." for key in sorted(unknown)})
        return super().to_internal_value(data)


class DocumentRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentRequest
        fields = ["id", "label", "status"]
        read_only_fields = ["id", "status"]

    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            unknown = set(data) - {"label"}
            if unknown:
                raise serializers.ValidationError({key: "This field is not writable." for key in sorted(unknown)})
        return super().to_internal_value(data)
