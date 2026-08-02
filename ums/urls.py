from django.urls import path
from .views import (
    register,
    login,
    verify_otp,
    resend_otp,
    logout,
    change_password,
    ProfileDetailView,
)

urlpatterns = [

    path("auth/register/", register, name="ums-register"),
    path("auth/login/", login, name="ums-login"),
    path("auth/verify-otp/", verify_otp, name="ums-verify-otp"),
    path("auth/resend-otp/", resend_otp, name="ums-resend-otp"),
    path("auth/logout/", logout, name="ums-logout"),
    path("auth/change-password/", change_password, name="ums-change-password"),

    path("profile/", ProfileDetailView.as_view(), name="ums-profile-detail"),
]
