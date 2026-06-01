from rest_framework import generics, permissions
from .models import Profile
from .serializers import ProfileSerializer


class ProfileDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        profile, _ = Profile.objects.get_or_create(user=self.request.user)
        return profile

from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User
from .otp import OTP
from .serializers import (
    RegisterSerializer,
    LoginSerializer,
    OTPVerifySerializer,
    ResendOTPSerializer,
    UserProfileSerializer,
    UpdateProfileSerializer,
    ChangePasswordSerializer,
)


# ── Token Helper ──────────────────────────────────────────────────────────────

def get_tokens(user):
    """Return a fresh access + refresh JWT pair for a user."""
    refresh = RefreshToken.for_user(user)
    return {
        "refresh": str(refresh),
        "access":  str(refresh.access_token),
    }


# ── Register ──────────────────────────────────────────────────────────────────

@api_view(["POST"])
@permission_classes([AllowAny])
def register(request):
    """
    POST /api/auth/register/

    Body (JSON):
    {
        "full_name":        "Mallam Ibrahim",
        "role":             "farmer",          // farmer | driver | buyer
        "phone":            "08012345678",     // required if no email
        "email":            "me@example.com",  // required if no phone
        "password":         "mypassword123",
        "confirm_password": "mypassword123",
        "state":            "Oyo State",       // optional at registration
        "lga":              "Ogbomosho"        // optional at registration
    }

    On success:
    - Creates the user account
    - If phone: sends OTP via SMS (Termii) for verification
    - If email: sends verification link
    - Returns JWT tokens immediately so they can use the app
      while verification completes in the background
    """
    serializer = RegisterSerializer(data=request.data)

    if not serializer.is_valid():
        return Response(
            {"success": False, "errors": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user   = serializer.save()
    tokens = get_tokens(user)

    return Response(
        {
            "success": True,
            "message": _registration_message(user),
            "tokens":  tokens,
            "user":    UserProfileSerializer(user).data,
        },
        status=status.HTTP_201_CREATED,
    )


def _registration_message(user):
    if user.phone and user.email:
        return f"Account created! We sent an OTP to {user.phone}. Verify to unlock all features."
    if user.phone:
        return f"Account created! Enter the 6-digit OTP sent to {user.phone} to verify."
    return f"Account created! Check {user.email} for a verification link."


# ── Login ─────────────────────────────────────────────────────────────────────

@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    """
    POST /api/auth/login/

    Body:
    {
        "identifier": "08012345678",   // phone OR email
        "password":   "mypassword123"
    }

    Returns JWT tokens + full user profile.
    Updates last_seen timestamp.
    """
    serializer = LoginSerializer(data=request.data)

    if not serializer.is_valid():
        return Response(
            {"success": False, "errors": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = serializer.validated_data["user"]

    # Update last seen
    user.last_seen = timezone.now()
    user.save(update_fields=["last_seen"])

    return Response(
        {
            "success": True,
            "tokens": get_tokens(user),
            "user":   UserProfileSerializer(user).data,
        }
    )


# ── OTP: Verify Phone ─────────────────────────────────────────────────────────

@api_view(["POST"])
@permission_classes([AllowAny])
def verify_otp(request):
    """
    POST /api/auth/verify-otp/

    Body:
    {
        "phone": "08012345678",
        "code":  "482910"
    }

    Marks phone_verified = True on success.
    No auth header needed (user may not be logged in yet).
    """
    serializer = OTPVerifySerializer(data=request.data)

    if not serializer.is_valid():
        return Response(
            {"success": False, "errors": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = serializer.validated_data["user"]

    return Response(
        {
            "success": True,
            "message": "Phone verified successfully! Your account is fully active.",
            "user":    UserProfileSerializer(user).data,
        }
    )


# ── OTP: Resend ───────────────────────────────────────────────────────────────

@api_view(["POST"])
@permission_classes([AllowAny])
def resend_otp(request):
    """
    POST /api/auth/resend-otp/

    Body: { "phone": "08012345678" }

    Rate-limited: one new OTP per 60 seconds.
    """
    serializer = ResendOTPSerializer(data=request.data)

    if not serializer.is_valid():
        return Response(
            {"success": False, "errors": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    phone = serializer.validated_data["phone"]
    user  = User.objects.get(phone=phone)

    # Simple rate limit: check if an OTP was created in the last 60 seconds
    from datetime import timedelta
    from django.utils import timezone as tz
    recent = OTP.objects.filter(
        user=user,
        created_at__gte=tz.now() - timedelta(seconds=60)
    ).exists()

    if recent:
        return Response(
            {"success": False, "message": "Please wait 60 seconds before requesting a new OTP."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    otp = OTP.generate(user)
    # TODO: send_otp_sms(phone, otp.code)

    return Response({"success": True, "message": f"New OTP sent to {phone}."})


# ── Logout ────────────────────────────────────────────────────────────────────

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout(request):
    """
    POST /api/auth/logout/
    Header: Authorization: Bearer <access_token>

    Body: { "refresh": "<refresh_token>" }

    Blacklists the refresh token so it can't be reused.
    Requires simplejwt's TokenBlacklist app in INSTALLED_APPS.
    """
    try:
        refresh_token = request.data.get("refresh")
        token = RefreshToken(refresh_token)
        token.blacklist()
        return Response({"success": True, "message": "Logged out successfully."})
    except Exception:
        return Response(
            {"success": False, "message": "Invalid or already expired token."},
            status=status.HTTP_400_BAD_REQUEST,
        )


# ── Profile: View & Update ────────────────────────────────────────────────────

@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def profile(request):
    """
    GET  /api/auth/profile/  → returns current user's full profile
    PATCH /api/auth/profile/ → update profile fields (role-specific details)

    Header: Authorization: Bearer <access_token>

    PATCH body example (driver filling in truck info after registration):
    {
        "truck_type":     "3-ton pickup",
        "truck_capacity": "3 tonnes",
        "plate_number":   "KJA-123-AB",
        "lga":            "Ibadan North"
    }
    """
    if request.method == "GET":
        return Response(UserProfileSerializer(request.user).data)

    serializer = UpdateProfileSerializer(
        request.user, data=request.data, partial=True
    )
    if not serializer.is_valid():
        return Response(
            {"success": False, "errors": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    serializer.save()
    return Response(
        {
            "success": True,
            "message": "Profile updated.",
            "user":    UserProfileSerializer(request.user).data,
        }
    )


# ── Change Password ───────────────────────────────────────────────────────────

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def change_password(request):
    """
    POST /api/auth/change-password/
    Header: Authorization: Bearer <access_token>

    Body:
    {
        "old_password": "currentpass",
        "new_password": "newstrongpass123"
    }
    """
    serializer = ChangePasswordSerializer(
        data=request.data, context={"request": request}
    )

    if not serializer.is_valid():
        return Response(
            {"success": False, "errors": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    request.user.set_password(serializer.validated_data["new_password"])
    request.user.save(update_fields=["password"])

    return Response(
        {"success": True, "message": "Password changed. Please log in again."}
    )


# ── Token Refresh (delegated to simplejwt) ────────────────────────────────────
# No custom view needed — add this to urls.py:
# path("api/auth/token/refresh/", TokenRefreshView.as_view())