from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Internal staff user. Owners do not log in: they use a tracking code."""

    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Administrador de postventa"
        ENGINEER = "ENGINEER", "Ingeniero / Técnico"

    role = models.CharField("Rol", max_length=10, choices=Role.choices, default=Role.ENGINEER)

    @property
    def is_postventa_admin(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    def __str__(self):
        return self.get_full_name() or self.username
