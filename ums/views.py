from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User, Profile
from .serializers import (
    RegisterSerializer,
    LoginSerializer,
    OTPVerifySerializer,
    ResendOTPSerializer,
    UserProfileSerializer,
    UpdateProfileSerializer,
    ChangePasswordSerializer,
)

def get_tokens(user):

    refresh = RefreshToken.for_user(user)
    return {
        "refresh": str(refresh),
        "access": str(refresh.access_token),
    }

@api_view(["POST"])
@permission_classes([AllowAny])
def register(request):

    serializer = RegisterSerializer(data=request.data)

    if not serializer.is_valid():
        return Response(
            {"success": False, "errors": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = serializer.save()
    tokens = get_tokens(user)

    return Response(
        {
            "success": True,
            "message": _registration_message(user),
            "tokens": tokens,
            "user": UserProfileSerializer(user).data,
        },
        status=status.HTTP_201_CREATED,
    )

def _registration_message(user):

    if user.phone and user.email:
        return f"Account created! We sent an OTP to {user.phone}. Verify to unlock all features."
    if user.phone:
        return f"Account created! Enter the 6-digit OTP sent to {user.phone} to verify."
    return f"Account created! Check {user.email} for a verification link."

@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):

    serializer = LoginSerializer(data=request.data)

    if not serializer.is_valid():
        return Response(
            {"success": False, "errors": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = serializer.validated_data["user"]

    user.last_seen = timezone.now()
    user.save(update_fields=["last_seen"])

    return Response(
        {
            "success": True,
            "tokens": get_tokens(user),
            "user": UserProfileSerializer(user).data,
        }
    )

@api_view(["POST"])
@permission_classes([AllowAny])
def verify_otp(request):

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
            "user": UserProfileSerializer(user).data,
        }
    )

@api_view(["POST"])
@permission_classes([AllowAny])
def resend_otp(request):

    serializer = ResendOTPSerializer(data=request.data)

    if not serializer.is_valid():
        return Response(
            {"success": False, "errors": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    phone = serializer.validated_data["phone"]
    user = User.objects.get(phone=phone)

    from datetime import timedelta
    from django.utils import timezone as tz
    from .models import OTP

    recent = OTP.objects.filter(
        user=user,
        created_at__gte=tz.now() - timedelta(seconds=60),
    ).exists()

    if recent:
        return Response(
            {"success": False, "message": "Please wait 60 seconds before requesting a new OTP."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    OTP.generate(user)

    return Response({"success": True, "message": f"New OTP sent to {phone}."})

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout(request):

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

class ProfileDetailView(generics.RetrieveUpdateAPIView):

    serializer_class = UpdateProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):

        profile, _ = Profile.objects.get_or_create(
            user=self.request.user,
            defaults={"role": self.request.user.role},
        )
        return profile

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def change_password(request):

    serializer = ChangePasswordSerializer(data=request.data, context={"request": request})

    if not serializer.is_valid():
        return Response(
            {"success": False, "errors": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    request.user.set_password(serializer.validated_data["new_password"])
    request.user.save(update_fields=["password"])

    return Response({"success": True, "message": "Password changed. Please log in again."})
