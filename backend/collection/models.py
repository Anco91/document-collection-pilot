from django.db import models


class Dossier(models.Model):
    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE)
    title = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~models.Q(title=""), name="dossier_title_nonempty"),
        ]
