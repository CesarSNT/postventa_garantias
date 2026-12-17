from django.db import models

from .constants import Urgency


class SlaPolicy(models.Model):
    """Maximum response time per urgency level (editable by the admin)."""

    urgency = models.CharField("Urgencia", max_length=10, choices=Urgency.choices, unique=True)
    response_hours = models.PositiveIntegerField("Horas máximas de respuesta")

    class Meta:
        verbose_name = "política de tiempo de respuesta"
        verbose_name_plural = "políticas de tiempo de respuesta"

    def __str__(self):
        return f"{self.get_urgency_display()}: {self.response_hours} h"


class KeywordRule(models.Model):
    """Words in the description that raise the urgency score (used from Sprint 2)."""

    keyword = models.CharField("Palabra clave", max_length=60, unique=True)
    points = models.PositiveSmallIntegerField("Puntos", default=1)
    active = models.BooleanField("Activa", default=True)

    class Meta:
        ordering = ["-points", "keyword"]
        verbose_name = "regla por palabra clave"
        verbose_name_plural = "reglas por palabra clave"

    def __str__(self):
        return f"{self.keyword} (+{self.points})"
