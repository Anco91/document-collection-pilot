from collections.abc import Mapping

from rest_framework import serializers

from .models import Dossier


class DossierSerializer(serializers.ModelSerializer):
    counters = serializers.SerializerMethodField()

    class Meta:
        model = Dossier
        fields = ["id", "title", "counters"]
        read_only_fields = ["id", "counters"]

    def get_counters(self, obj) -> dict[str, int]:
        return dict(total=0, pending=0, submitted=0, accepted=0, rejected=0)

    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            unknown = set(data) - {"title"}
            if unknown:
                raise serializers.ValidationError({key: "This field is not writable." for key in sorted(unknown)})
        return super().to_internal_value(data)
