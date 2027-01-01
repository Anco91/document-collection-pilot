from django.db import models


class Dossier(models.Model):
    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE)
    title = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~models.Q(title=""), name="dossier_title_nonempty"),
        ]


class DocumentRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUBMITTED = "submitted", "Submitted"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"

    dossier = models.ForeignKey(Dossier, on_delete=models.PROTECT, related_name="requests")
    label = models.CharField(max_length=255)
    status = models.CharField(max_length=9, choices=Status.choices, default=Status.PENDING)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~models.Q(label=""), name="request_label_nonempty"),
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "submitted", "accepted", "rejected"]),
                name="request_status_valid",
            ),
        ]
