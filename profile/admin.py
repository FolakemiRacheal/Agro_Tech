from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Profile, Farm, Vehicle, Trip
from .otp import OTP


# ── Profile ───────────────────────────────────────────────────────────────────

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display  = ("__str__", "role", "phone")
    list_filter   = ("role",)
    search_fields = ("user__email", "phone")


# ── Farm ──────────────────────────────────────────────────────────────────────

@admin.register(Farm)
class FarmAdmin(admin.ModelAdmin):
    list_display  = ("crop_name", "farmer", "status", "harvest_date", "harvest_quantity", "created_at")
    list_filter   = ("status",)
    search_fields = ("crop_name", "farmer__user__email")
    ordering      = ("-created_at",)


# ── Vehicle ───────────────────────────────────────────────────────────────────

@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display  = ("truck_type", "owner", "plate_number", "max_capacity", "is_available", "last_updated")
    list_filter   = ("is_available", "truck_type")
    search_fields = ("plate_number", "owner__user__email")


# ── Trip ──────────────────────────────────────────────────────────────────────

@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display  = ("__str__", "status", "weather_risk_score", "scheduled_at", "delivered_at")
    list_filter   = ("status",)
    search_fields = ("farm__crop_name",)
    ordering      = ("-scheduled_at",)


# ── OTP ───────────────────────────────────────────────────────────────────────

@admin.register(OTP)
class OTPAdmin(admin.ModelAdmin):
    list_display    = ("user", "code", "is_used", "attempts", "created_at")
    list_filter     = ("is_used",)
    search_fields   = ("user__phone",)
    ordering        = ("-created_at",)
    readonly_fields = ("created_at",)