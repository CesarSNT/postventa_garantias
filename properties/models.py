from django.conf import settings  
from django.db import models


class Project(models.Model):
    name = models.CharField("Proyecto", max_length=120, unique=True)
    city = models.CharField("Ciudad", max_length=80, blank=True)
    active = models.BooleanField("Activo", default=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "proyecto"

    def __str__(self):
        return self.name


class Tower(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="towers")
    name = models.CharField("Torre", max_length=60)

    class Meta:
        ordering = ["project", "name"]
        unique_together = [("project", "name")]
        verbose_name = "torre"

    def __str__(self):
        return f"{self.project} - {self.name}"


class Owner(models.Model):
    full_name = models.CharField("Nombre completo", max_length=150)
    document_number = models.CharField("Documento", max_length=20, unique=True)
    email = models.EmailField("Correo", blank=True)
    phone = models.CharField("Teléfono", max_length=20, blank=True)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="owner_profile",
                                verbose_name="Cuenta de acceso")

    class Meta:
        ordering = ["full_name"]
        verbose_name = "propietario"

    def __str__(self):
        return f"{self.full_name} ({self.document_number})"
    
class Apartment(models.Model):
    tower = models.ForeignKey(Tower, on_delete=models.CASCADE, related_name="apartments")
    number = models.CharField("Apartamento", max_length=10)
    owner = models.ForeignKey(Owner, on_delete=models.SET_NULL, null=True, blank=True,
                              related_name="apartments")
    delivery_date = models.DateField("Fecha de entrega", null=True, blank=True)

    class Meta:
        ordering = ["tower", "number"]
        unique_together = [("tower", "number")]
        verbose_name = "apartamento"

    @property
    def project(self):
        return self.tower.project

    def __str__(self):
        return f"{self.tower} - Apto {self.number}"
