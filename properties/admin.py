from django.contrib import admin

from .models import Apartment, Owner, Project, Tower


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "active")


@admin.register(Tower)
class TowerAdmin(admin.ModelAdmin):
    list_display = ("name", "project")
    list_filter = ("project",)


@admin.register(Owner)
class OwnerAdmin(admin.ModelAdmin):
    list_display = ("full_name", "document_number", "email", "phone")
    search_fields = ("full_name", "document_number")


@admin.register(Apartment)
class ApartmentAdmin(admin.ModelAdmin):
    list_display = ("__str__", "owner", "delivery_date")
    list_filter = ("tower__project", "tower")
    search_fields = ("number", "owner__full_name", "owner__document_number")
