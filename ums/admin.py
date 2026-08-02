from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User, Profile, OTP

@admin.register(User)
class UserAdmin(BaseUserAdmin):

    ordering = ("-date_joined",)
    list_display = ("full_name", "role", "phone", "email", "is_active", "date_joined")
    list_filter = ("role", "is_active", "phone_verified", "email_verified")
    search_fields = ("full_name", "phone", "email")
    readonly_fields = ("id", "date_joined", "last_seen")

    fieldsets = (
        (None, {"fields": ("phone", "email", "password")}),
        ("Personal info", {"fields": ("full_name", "role")}),
        ("Verification", {"fields": ("phone_verified", "email_verified")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Important dates", {"fields": ("last_login", "date_joined", "last_seen")}),
    )
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("phone", "email", "full_name", "role", "password1", "password2"),
        }),
    )

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("__str__", "role", "phone", "state", "lga")
    list_filter = ("role", "state")
    search_fields = ("user__email", "user__phone", "phone")

@admin.register(OTP)
class OTPAdmin(admin.ModelAdmin):
    list_display = ("user", "code", "is_used", "attempts", "created_at")
    list_filter = ("is_used",)
    search_fields = ("user__phone",)
    ordering = ("-created_at",)
    readonly_fields = ("created_at",)
