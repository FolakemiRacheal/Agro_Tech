from django.contrib import admin
from .models import Vehicle, Trip

@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ("truck_type", "owner", "plate_number", "max_capacity", "is_available", "last_updated")
    list_filter = ("is_available", "truck_type")
    search_fields = ("plate_number", "owner__user__email")

@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display = ("__str__", "status", "weather_risk_score", "scheduled_at", "delivered_at")
    list_filter = ("status",)
    search_fields = ("farm__crop_name",)
    ordering = ("-scheduled_at",)
