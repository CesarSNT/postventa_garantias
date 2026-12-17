import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone

from classification.constants import URGENCY_ORDER, Urgency
from classification.services import due_date_for, evaluate
from properties.models import Apartment, Owner


# No 0/O/1/I so the code is easy to read aloud or copy from a phone call.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def random_suffix(length=4):
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))


class Category(models.Model):
    name = models.CharField("Categoría", max_length=80, unique=True)
    base_urgency = models.CharField("Urgencia base", max_length=10, choices=Urgency.choices,
                                    default=Urgency.MEDIUM)
    warranty_months = models.PositiveIntegerField("Meses de garantía", default=12)

    class Meta:
        ordering = ["name"]
        verbose_name = "categoría"

    def __str__(self):
        return self.name


class Status(models.TextChoices):
    RECEIVED = "RECEIVED", "Recibido"
    ASSIGNED = "ASSIGNED", "Asignado"
    IN_PROGRESS = "IN_PROGRESS", "En reparación"
    RESOLVED = "RESOLVED", "Reparado"
    CLOSED = "CLOSED", "Cerrado"
    REJECTED = "REJECTED", "No aplica garantía"


class Claim(models.Model):
    code = models.CharField("Código", max_length=20, unique=True, editable=False, blank=True)
    apartment = models.ForeignKey(Apartment, on_delete=models.PROTECT, related_name="claims")
    owner = models.ForeignKey(Owner, on_delete=models.PROTECT, related_name="claims")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="claims")
    title = models.CharField("Resumen", max_length=120)
    description = models.TextField("Descripción")
    urgency = models.CharField("Urgencia", max_length=10, choices=Urgency.choices,
                               default=Urgency.MEDIUM)
    status = models.CharField("Estado", max_length=12, choices=Status.choices,
                              default=Status.RECEIVED)
    in_warranty = models.BooleanField("Dentro de garantía", default=True)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="assigned_claims")
    created_at = models.DateTimeField("Radicado", default=timezone.now)
    due_at = models.DateTimeField("Fecha límite de respuesta", null=True, blank=True)
    classification_note = models.TextField("Cómo se clasificó", blank=True)
    first_response_at = models.DateTimeField("Primera respuesta", null=True, blank=True)
    resolved_at = models.DateTimeField("Reparado", null=True, blank=True)
    closed_at = models.DateTimeField("Cerrado", null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "solicitud"
        verbose_name_plural = "solicitudes"

    def __str__(self):
        return f"{self.code} - {self.title}"

    @property
    def urgency_weight(self):
        return URGENCY_ORDER[Urgency(self.urgency)]

    @property
    def is_overdue(self):
        """Response SLA missed: nobody has attended the claim and the deadline passed."""
        return bool(self.due_at and self.first_response_at is None
                    and self.status not in (Status.CLOSED, Status.REJECTED)
                    and timezone.now() > self.due_at)

    @property
    def is_open(self):
        return self.status not in (Status.CLOSED, Status.REJECTED)

    def _check_warranty(self):
        delivered = self.apartment.delivery_date
        if not delivered:
            return True
        months = self.category.warranty_months
        year = delivered.year + (delivered.month - 1 + months) // 12
        month = (delivered.month - 1 + months) % 12 + 1
        day = min(delivered.day, 28)
        return self.created_at.date() <= delivered.replace(year=year, month=month, day=day)

    def save(self, *args, **kwargs):
        creating = self._state.adding
        if creating:
            self.urgency, self.classification_note = evaluate(
                self.category, f"{self.title} {self.description}")
            self.in_warranty = self._check_warranty()
            self.due_at = due_date_for(self.urgency, self.created_at)
        super().save(*args, **kwargs)
        if creating and not self.code:
            # Unique, readable code built from the primary key.
            self.code = f"GAR-{self.created_at.year}-{self.pk:05d}-{random_suffix()}"
            super().save(update_fields=["code"])
            # Traceability guarantee: every claim starts its history, however it was created.
            note = "Solicitud radicada."
            if not self.in_warranty:
                note += " El plazo de garantía de esta categoría parece vencido; será revisada por postventa."
            ClaimUpdate.objects.create(claim=self, status=Status.RECEIVED, comment=note,
                                       created_at=self.created_at)


def claim_photo_path(instance, filename):
    return f"claims/{instance.claim.code or instance.claim_id}/{filename}"


class ClaimPhoto(models.Model):
    class Kind(models.TextChoices):
        REPORT = "REPORT", "Reporte del propietario"
        SOLUTION = "SOLUTION", "Evidencia de la solución"

    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.REPORT)
    claim = models.ForeignKey(Claim, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField("Foto", upload_to=claim_photo_path)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "foto"


class ClaimUpdate(models.Model):
    """Full history of a claim: every status change or note is recorded here."""

    claim = models.ForeignKey(Claim, on_delete=models.CASCADE, related_name="updates")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                               on_delete=models.SET_NULL)
    status = models.CharField("Estado", max_length=12, choices=Status.choices)
    comment = models.TextField("Comentario", blank=True)
    visible_to_owner = models.BooleanField("Visible para el propietario", default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at", "id"]
        verbose_name = "actualización"
        verbose_name_plural = "historial"

    def __str__(self):
        return f"{self.claim.code} -> {self.get_status_display()}"


class Rating(models.Model):
    claim = models.OneToOneField(Claim, on_delete=models.CASCADE, related_name="rating")
    score = models.PositiveSmallIntegerField("Calificación (1-5)")
    comment = models.TextField("Comentario", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "calificación"
        verbose_name_plural = "calificaciones"
