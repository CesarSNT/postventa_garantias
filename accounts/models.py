from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Platform user. Staff (admin / engineer) manage cases; owners log in to see their own cases."""

    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Administrador de postventa"
        ENGINEER = "ENGINEER", "Ingeniero / Técnico"
        OWNER = "OWNER", "Propietario"

    role = models.CharField("Rol", max_length=10, choices=Role.choices, default=Role.ENGINEER)

    @property
    def is_owner(self):
        return self.role == self.Role.OWNER

    @property
    def is_postventa_admin(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    def __str__(self):
        return self.get_full_name() or self.username