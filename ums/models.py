import random
import string
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,
)
from django.contrib.gis.db import models
from django.utils import timezone

class UserManager(BaseUserManager):

    def _create_user(self, password, phone=None, email=None, **extra_fields):

        if not phone and not email:
            raise ValueError("A phone number or email address is required.")
        if email:

            email = self.normalize_email(email)

        user = self.model(phone=phone, email=email, **extra_fields)

        user.set_password(password)

        user.save(using=self._db)
        return user

    def create_user(self, password=None, phone=None, email=None, **extra_fields):

        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(password, phone=phone, email=email, **extra_fields)

    def create_superuser(self, email, password, **extra_fields):

        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", "admin")
        return self._create_user(password, email=email, **extra_fields)

class User(AbstractBaseUser, PermissionsMixin):

    class Role(models.TextChoices):

        FARMER = "farmer", "Farmer"
        TRANSPORTER = "transporter", "Transporter"
        BUYER = "buyer", "Buyer"
        LABORER = "laborer", "Laborer"
        COOPERATIVE = "cooperative", "Cooperative"
        ADMIN = "admin", "Admin"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    phone = models.CharField(max_length=20, unique=True, null=True, blank=True)
    email = models.EmailField(unique=True, null=True, blank=True)

    full_name = models.CharField(max_length=120)
    role = models.CharField(max_length=15, choices=Role.choices)

    phone_verified = models.BooleanField(default=False)
    email_verified = models.BooleanField(default=False)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    date_joined = models.DateTimeField(default=timezone.now)
    last_seen = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        constraints = [

            models.CheckConstraint(
                check=~models.Q(phone=None, email=None),
                name="user_requires_phone_or_email",
            )
        ]

    def __str__(self):

        return f"{self.full_name} ({self.role}) — {self.phone or self.email}"

    @property
    def identifier(self):

        return self.phone or self.email

class Profile(models.Model):

    FARMER = "farmer"
    TRANSPORTER = "transporter"
    BUYER = "buyer"
    LABORER = "laborer"
    COOPERATIVE = "cooperative"

    ROLE_CHOICES = [
        (FARMER, "Farmer"),
        (TRANSPORTER, "Transporter"),
        (BUYER, "Buyer"),
        (LABORER, "Laborer"),
        (COOPERATIVE, "Cooperative"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    phone = models.CharField(max_length=20, blank=True)

    state = models.CharField(max_length=80, blank=True)
    lga = models.CharField(max_length=80, blank=True)
    profile_pic = models.URLField(blank=True)
    base_location = models.PointField(null=True, blank=True)
    farm_size = models.CharField(max_length=50, blank=True)
    main_crop = models.CharField(max_length=80, blank=True)

    truck_type = models.CharField(max_length=50, blank=True)
    truck_capacity = models.CharField(max_length=50, blank=True)
    plate_number = models.CharField(max_length=20, blank=True)

    market_name = models.CharField(max_length=120, blank=True)
    business_type = models.CharField(max_length=80, blank=True)

    class Meta:
        verbose_name = "Profile"
        verbose_name_plural = "Profiles"

    def __str__(self):

        return f"{self.user.full_name} — {self.role}"

class OTP(models.Model):

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="otps")
    code = models.CharField(max_length=6)
    is_used = models.BooleanField(default=False)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    EXPIRY_MINUTES = 10
    MAX_ATTEMPTS = 5

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"OTP for {self.user.phone} — {'used' if self.is_used else 'active'}"

    @classmethod
    def generate(cls, user):

        cls.objects.filter(user=user, is_used=False).update(is_used=True)

        code = "".join(random.choices(string.digits, k=6))
        return cls.objects.create(user=user, code=code)

    @property
    def is_expired(self):

        return timezone.now() > self.created_at + timedelta(minutes=self.EXPIRY_MINUTES)

    @property
    def is_locked(self):

        return self.attempts >= self.MAX_ATTEMPTS

    def verify(self, submitted_code):

        if self.is_used:
            return False, "This OTP has already been used."
        if self.is_expired:
            return False, "OTP expired. Request a new one."
        if self.is_locked:
            return False, "Too many attempts. Request a new OTP."

        self.attempts += 1
        self.save(update_fields=["attempts"])

        if self.code != submitted_code:
            remaining = self.MAX_ATTEMPTS - self.attempts
            return False, f"Wrong code. {remaining} attempt(s) left."

        self.is_used = True
        self.save(update_fields=["is_used"])
        return True, None
