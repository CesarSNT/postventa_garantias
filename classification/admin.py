from django.contrib import admin

from .models import KeywordRule, SlaPolicy

admin.site.register(SlaPolicy)


@admin.register(KeywordRule)
class KeywordRuleAdmin(admin.ModelAdmin):
    list_display = ("keyword", "points", "active")
    list_editable = ("points", "active")
