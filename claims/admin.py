from django.contrib import admin

from .models import Category, Claim, ClaimPhoto, ClaimUpdate, Rating


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "base_urgency", "warranty_months")
    list_editable = ("base_urgency", "warranty_months")


class PhotoInline(admin.TabularInline):
    model = ClaimPhoto
    extra = 0


class UpdateInline(admin.TabularInline):
    model = ClaimUpdate
    extra = 0


@admin.register(Claim)
class ClaimAdmin(admin.ModelAdmin):
    list_display = ("code", "title", "apartment", "category", "urgency", "status", "assigned_to",
                    "due_at")
    list_filter = ("urgency", "status", "category", "apartment__tower__project")
    search_fields = ("code", "title", "owner__full_name", "owner__document_number")
    inlines = [PhotoInline, UpdateInline]


admin.site.register(Rating)
