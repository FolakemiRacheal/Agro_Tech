import re
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import User, Profile, OTP

NIGERIAN_PHONE_RE = re.compile(r"^(\+234|0)[789][01]\d{8}$")

def normalize_phone(phone: str) -> str:

    phone = phone.strip().replace(" ", "")
    if phone.startswith("0"):
        return "+234" + phone[1:]
    return phone

def is_valid_nigerian_phone(phone: str) -> bool:

    return bool(NIGERIAN_PHONE_RE.match(phone))

class ProfileSerializer(serializers.ModelSerializer):

    class Meta:
        model = Profile
        fields = [
            "role", "phone", "base_location",
            "state", "lga", "profile_pic",
            "farm_size", "main_crop",
            "truck_type", "truck_capacity", "plate_number",
            "market_name", "business_type",
        ]

        read_only_fields = ["role"]

class RegisterSerializer(serializers.ModelSerializer):

    password = serializers.CharField(write_only=True, min_length=6)
    confirm_password = serializers.CharField(write_only=True)
    phone = serializers.CharField(required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ["phone", "email", "password", "confirm_password", "full_name", "role"]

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
        validate_password(value)
        return value

    def validate(self, attrs):
        phone = attrs.get("phone", "")
        email = attrs.get("email", "")

        if not phone and not email:
            raise serializers.ValidationError(
                {"phone": "Provide a phone number, an email address, or both."}
            )

        if attrs["password"] != attrs.pop("confirm_password"):
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})

        return attrs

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

        Profile.objects.create(user=user, role=user.role, phone=phone or "")

        if phone:
            OTP.generate(user)

        if email:
            pass

        return user

class LoginSerializer(serializers.Serializer):

    identifier = serializers.CharField(help_text="Phone number (08012345678) or email address")
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        identifier = attrs["identifier"].strip()
        password = attrs["password"]

        looks_like_phone = (
            identifier.startswith(("+", "0")) and identifier[1:].isdigit()
        ) or identifier.isdigit()

        if looks_like_phone:
            identifier = normalize_phone(identifier)
            user = User.objects.filter(phone=identifier).first()
        else:
            user = User.objects.filter(email=identifier.lower()).first()

        if not user:
            raise serializers.ValidationError({"identifier": "No account found with this phone or email."})

        if not user.check_password(password):
            raise serializers.ValidationError({"password": "Incorrect password."})

        if not user.is_active:
            raise serializers.ValidationError({"identifier": "This account has been deactivated. Contact support."})

        attrs["user"] = user
        return attrs

class OTPVerifySerializer(serializers.Serializer):
    phone = serializers.CharField()
    code = serializers.CharField(min_length=6, max_length=6)

    def validate_phone(self, value):
        return normalize_phone(value)

    def validate(self, attrs):
        phone = attrs["phone"]
        code = attrs["code"]

        user = User.objects.filter(phone=phone).first()
        if not user:
            raise serializers.ValidationError({"phone": "No account with this phone number."})

        otp = OTP.objects.filter(user=user, is_used=False).order_by("-created_at").first()
        if not otp:
            raise serializers.ValidationError({"code": "No active OTP. Request a new one."})

        success, error = otp.verify(code)
        if not success:
            raise serializers.ValidationError({"code": error})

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

class UserProfileSerializer(serializers.ModelSerializer):

    profile = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "full_name", "role", "phone", "email",
            "phone_verified", "email_verified", "date_joined",
            "profile",
        ]
        read_only_fields = ["id", "role", "phone_verified", "email_verified", "date_joined"]

    def get_profile(self, user):

        profile = getattr(user, "profile", None)
        return ProfileSerializer(profile).data if profile else None

class UpdateProfileSerializer(serializers.ModelSerializer):

    class Meta:
        model = Profile
        fields = [
            "phone", "state", "lga", "profile_pic",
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
