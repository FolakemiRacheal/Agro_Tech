from rest_framework import serializers
from .models import Profile


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profile
        fields = ["id", "user", "role", "phone", "base_location"]
        read_only_fields = ["user"]


import re
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from .models import User
from .otp import OTP


# ── Helpers ───────────────────────────────────────────────────────────────────

NIGERIAN_PHONE_RE = re.compile(r"^(\+234|0)[789][01]\d{8}$")

def normalize_phone(phone: str) -> str:
    """Convert 08012345678 → +2348012345678"""
    phone = phone.strip().replace(" ", "")
    if phone.startswith("0"):
        return "+234" + phone[1:]
    return phone

def is_valid_nigerian_phone(phone: str) -> bool:
    return bool(NIGERIAN_PHONE_RE.match(phone))


# ── Registration ──────────────────────────────────────────────────────────────

class RegisterSerializer(serializers.ModelSerializer):
    """
    Accepts phone OR email (or both). Password always required.
    Role is chosen by the user during sign-up.

    Minimal fields up front — role-specific details are collected
    in a separate profile-update step (keeps registration fast).
    """

    password         = serializers.CharField(write_only=True, min_length=6)
    confirm_password = serializers.CharField(write_only=True)
    phone            = serializers.CharField(required=False, allow_blank=True)
    email            = serializers.EmailField(required=False, allow_blank=True)

    class Meta:
        model  = User
        fields = [
            "phone", "email", "password", "confirm_password",
            "full_name", "role", "state", "lga",
        ]

    # ── Field-level validation ─────────────────────────────────────────────────

    def validate_phone(self, value):
        if not value:
            return value
        normalized = normalize_phone(value)
        if not is_valid_nigerian_phone(normalized):
            raise serializers.ValidationError(
                "Enter a valid Nigerian phone number (e.g. 08012345678 or +2348012345678)."
            )
        if User.objects.filter(phone=normalized).exists():
            raise serializers.ValidationError("This phone number is already registered.")
        return normalized

    def validate_email(self, value):
        if not value:
            return value
        if User.objects.filter(email=value.lower()).exists():
            raise serializers.ValidationError("This email is already registered.")
        return value.lower()

    def validate_password(self, value):
        validate_password(value)   # runs Django's built-in password validators
        return value

    # ── Object-level validation ────────────────────────────────────────────────

    def validate(self, attrs):
        phone = attrs.get("phone", "")
        email = attrs.get("email", "")

        if not phone and not email:
            raise serializers.ValidationError(
                {"phone": "Provide a phone number, an email address, or both."}
            )

        if attrs["password"] != attrs.pop("confirm_password"):
            raise serializers.ValidationError(
                {"confirm_password": "Passwords do not match."}
            )

        return attrs

    # ── Create ────────────────────────────────────────────────────────────────

    def create(self, validated_data):
        phone = validated_data.pop("phone", None) or None
        email = validated_data.pop("email", None) or None
        password = validated_data.pop("password")

        user = User.objects.create_user(
            password=password,
            phone=phone,
            email=email,
            **validated_data,
        )

        # If they registered with a phone, fire OTP immediately
        if phone:
            otp = OTP.generate(user)
            # TODO: send_otp_sms(phone, otp.code)
            # Plugs into Termii: POST https://api.ng.termii.com/api/sms/otp/send

        # If they registered with an email, send verification link
        if email:
            pass
            # TODO: send_verification_email(user)
            # Use Django's built-in email + a signed URL token

        return user


# ── Login ─────────────────────────────────────────────────────────────────────

class LoginSerializer(serializers.Serializer):
    """
    Login with phone OR email + password.
    Accepts Nigerian phone in any format (0801... or +23481...).
    """

    identifier = serializers.CharField(
        help_text="Phone number (08012345678) or email address"
    )
    password   = serializers.CharField(write_only=True)

    def validate(self, attrs):
        identifier = attrs["identifier"].strip()
        password   = attrs["password"]

        # Determine if identifier looks like a phone
        if identifier.startswith(("+", "0")) and identifier[1:].isdigit() or identifier.isdigit():
            identifier = normalize_phone(identifier)
            user = User.objects.filter(phone=identifier).first()
        else:
            user = User.objects.filter(email=identifier.lower()).first()

        if not user:
            raise serializers.ValidationError(
                {"identifier": "No account found with this phone or email."}
            )

        if not user.check_password(password):
            raise serializers.ValidationError(
                {"password": "Incorrect password."}
            )

        if not user.is_active:
            raise serializers.ValidationError(
                {"identifier": "This account has been deactivated. Contact support."}
            )

        attrs["user"] = user
        return attrs


# ── OTP Verification ──────────────────────────────────────────────────────────

class OTPVerifySerializer(serializers.Serializer):
    phone = serializers.CharField()
    code  = serializers.CharField(min_length=6, max_length=6)

    def validate_phone(self, value):
        return normalize_phone(value)

    def validate(self, attrs):
        phone = attrs["phone"]
        code  = attrs["code"]

        user = User.objects.filter(phone=phone).first()
        if not user:
            raise serializers.ValidationError({"phone": "No account with this phone number."})

        # Get the latest unused OTP
        otp = OTP.objects.filter(user=user, is_used=False).order_by("-created_at").first()
        if not otp:
            raise serializers.ValidationError({"code": "No active OTP. Request a new one."})

        success, error = otp.verify(code)
        if not success:
            raise serializers.ValidationError({"code": error})

        # Mark phone as verified
        user.phone_verified = True
        user.save(update_fields=["phone_verified"])
        attrs["user"] = user
        return attrs


class ResendOTPSerializer(serializers.Serializer):
    phone = serializers.CharField()

    def validate_phone(self, value):
        normalized = normalize_phone(value)
        if not User.objects.filter(phone=normalized).exists():
            raise serializers.ValidationError("No account with this phone number.")
        return normalized


# ── Profile ───────────────────────────────────────────────────────────────────

class UserProfileSerializer(serializers.ModelSerializer):
    """
    Returned after login / registration. Never exposes password.
    Role-specific fields are included but may be blank.
    """

    class Meta:
        model  = User
        fields = [
            "id", "full_name", "role", "phone", "email",
            "state", "lga", "phone_verified", "email_verified",
            "profile_pic",
            # Farmer
            "farm_size", "main_crop",
            # Driver
            "truck_type", "truck_capacity", "plate_number",
            # Buyer
            "market_name", "business_type",
            "date_joined",
        ]
        read_only_fields = [
            "id", "role", "phone_verified", "email_verified", "date_joined"
        ]


class UpdateProfileSerializer(serializers.ModelSerializer):
    """
    Lets users fill in role-specific details after registration.
    Role cannot be changed after sign-up.
    """

    class Meta:
        model  = User
        fields = [
            "full_name", "state", "lga", "profile_pic",
            "farm_size", "main_crop",
            "truck_type", "truck_capacity", "plate_number",
            "market_name", "business_type",
        ]


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=6)

    def validate_new_password(self, value):
        validate_password(value)
        return value

    def validate(self, attrs):
        user = self.context["request"].user
        if not user.check_password(attrs["old_password"]):
            raise serializers.ValidationError({"old_password": "Current password is incorrect."})
        return attrs