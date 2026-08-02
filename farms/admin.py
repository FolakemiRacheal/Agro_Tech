from django.contrib import admin
from .models import Farm

@admin.register(Farm)
class FarmAdmin(admin.ModelAdmin):
    list_display = ("crop_name", "farmer", "status", "harvest_date", "harvest_quantity", "created_at")
    list_filter = ("status",)
    search_fields = ("crop_name", "farmer__user__email")
    ordering = ("-created_at",)
