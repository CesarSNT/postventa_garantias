from django.db import models


class Urgency(models.TextChoices):
    CRITICAL = "CRITICAL", "Crítica"
    HIGH = "HIGH", "Alta"
    MEDIUM = "MEDIUM", "Media"
    LOW = "LOW", "Baja"


# Weight used to sort the engineers' queue (higher = more urgent).
URGENCY_ORDER = {Urgency.CRITICAL: 4, Urgency.HIGH: 3, Urgency.MEDIUM: 2, Urgency.LOW: 1}

# Default response time (hours) when the admin has not configured a policy yet.
DEFAULT_SLA_HOURS = {
    Urgency.CRITICAL: 4,
    Urgency.HIGH: 24,
    Urgency.MEDIUM: 72,
    Urgency.LOW: 240,
}
