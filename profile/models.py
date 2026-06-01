import uuid
from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.contrib.gis.db import models  # replaces django.db.models — gives us PointField
from django.utils import timezone


# ══════════════════════════════════════════════════════════════════════════════
#  USER MANAGER
# ══════════════════════════════════════════════════════════════════════════════

class UserManager(BaseUserManager):
    """
    Handles creation for phone-only, email-only, or both.
    At least one of phone or email is required.
    """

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


# ══════════════════════════════════════════════════════════════════════════════
#  USER MODEL  (AUTH_USER_MODEL)
# ══════════════════════════════════════════════════════════════════════════════

class User(AbstractBaseUser, PermissionsMixin):
    """
    Custom user model. Replaces Django's default auth.User.
    Set AUTH_USER_MODEL = "accounts.User" in settings.py.

    Identity lives here (login credentials).
    Business role & location live on Profile below.
    """

    class Role(models.TextChoices):
        FARMER      = "farmer",      "Farmer"
        TRANSPORTER = "transporter", "Transporter"
        BUYER       = "buyer",       "Buyer"
        ADMIN       = "admin",       "Admin"

    # ── Primary key ───────────────────────────────────────────────────────────
    id    = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # ── Login identifiers (phone OR email — at least one required) ────────────
    phone = models.CharField(max_length=20, unique=True, null=True, blank=True)
    email = models.EmailField(unique=True, null=True, blank=True)

    # ── Basic info ────────────────────────────────────────────────────────────
    full_name = models.CharField(max_length=120)
    role      = models.CharField(max_length=15, choices=Role.choices)

    # ── Verification flags ────────────────────────────────────────────────────
    phone_verified = models.BooleanField(default=False)
    email_verified = models.BooleanField(default=False)

    # ── Django required flags ─────────────────────────────────────────────────
    is_active  = models.BooleanField(default=True)
    is_staff   = models.BooleanField(default=False)

    # ── Timestamps ────────────────────────────────────────────────────────────
    date_joined = models.DateTimeField(default=timezone.now)
    last_seen   = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    # Django uses this field as the "username" for authentication lookups.
    # We override the actual lookup logic in our serializer/view,
    # but this must be set to a real field on the model.
    USERNAME_FIELD  = "email"
    REQUIRED_FIELDS = []   # nothing extra required beyond what manager handles

    class Meta:
        verbose_name        = "User"
        verbose_name_plural = "Users"
        constraints = [
            # DB-level guarantee: every user has phone OR email (or both)
            models.CheckConstraint(
                check=~models.Q(phone=None, email=None),
                name="user_requires_phone_or_email",
            )
        ]

    def __str__(self):
        return f"{self.full_name} ({self.role}) — {self.phone or self.email}"

    @property
    def identifier(self):
        """The login handle shown in responses."""
        return self.phone or self.email


# ══════════════════════════════════════════════════════════════════════════════
#  PROFILE  (business identity — extends User)
# ══════════════════════════════════════════════════════════════════════════════

class Profile(models.Model):
    """
    One-to-one extension of User.
    Holds role, base location, and any role-specific details
    that don't belong in the auth layer.

    Created automatically when a User registers (in the register view).
    """

    FARMER      = "farmer"
    TRANSPORTER = "transporter"
    BUYER       = "buyer"

    ROLE_CHOICES = [
        (FARMER,      "Farmer"),
        (TRANSPORTER, "Transporter"),
        (BUYER,       "Buyer"),
    ]

    user          = models.OneToOneField(
                        settings.AUTH_USER_MODEL,
                        on_delete=models.CASCADE,
                        related_name="profile",
                    )
    role          = models.CharField(max_length=20, choices=ROLE_CHOICES)

    # Phone lives here for SMS/OTP contact; email lives on User for login.
    phone         = models.CharField(max_length=20, blank=True)

    # GeoDjango point for the user's home base (farm / depot / market)
    base_location = models.PointField(null=True, blank=True)

    # ── Driver-specific ───────────────────────────────────────────────────────
    # (only populated when role == TRANSPORTER)
    plate_number  = models.CharField(max_length=20, blank=True)

    # ── Buyer-specific ────────────────────────────────────────────────────────
    market_name   = models.CharField(max_length=120, blank=True)
    business_type = models.CharField(max_length=80, blank=True)

    class Meta:
        verbose_name        = "Profile"
        verbose_name_plural = "Profiles"

    def __str__(self):
        return f"{self.user.full_name} — {self.role}"

class Farm(models.Model):
    """
    Represents one harvest job posted by a farmer.
    A farmer (Profile) can have many farms/harvests.
    """

    STATUS = [
        ("posted",    "Posted"),           # farmer just submitted it
        ("matched",   "Driver Matched"),   # a driver accepted
        ("in_transit","In Transit"),       # truck is on the road
        ("delivered", "Delivered"),        # arrived at market
        ("cancelled", "Cancelled"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # Only farmers should be linked here — enforce this in your serializer/view
    farmer           = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="farms")
    crop_name        = models.CharField(max_length=100)         # e.g. "Cassava", "Tomatoes"
    harvest_quantity = models.DecimalField(max_digits=10, decimal_places=2)  # in Tonnes
    harvest_date     = models.DateField()

    # ── Logistics ─────────────────────────────────────────────────────────────
    status           = models.CharField(max_length=20, choices=STATUS, default="posted")
    pickup_time      = models.DateTimeField(null=True, blank=True)  # scheduled pickup window
    destination      = models.CharField(max_length=200, blank=True) # target market / address
    notes            = models.TextField(blank=True)                 # anything the driver needs to know

    # ── Location ──────────────────────────────────────────────────────────────
    # Exact GPS coordinate of the farm gate — used for driver matching radius
    location         = models.PointField(srid=4326)

    # ── Timestamps ────────────────────────────────────────────────────────────
    created_at       = models.DateTimeField(auto_now_add=True)
    updated_at       = models.DateTimeField(auto_now=True)

    class Meta:
        ordering        = ["-created_at"]
        verbose_name    = "Farm Harvest"
        verbose_name_plural = "Farm Harvests"

    def __str__(self):
        return f"{self.crop_name} — {self.farmer.user.full_name} ({self.status})"


# ══════════════════════════════════════════════════════════════════════════════
#  VEHICLE  (a truck owned by a transporter)
# ══════════════════════════════════════════════════════════════════════════════

class Vehicle(models.Model):
    """
    A truck registered by a transporter (Profile with role=TRANSPORTER).
    One transporter can own multiple vehicles.
    current_location is updated by the driver's app via PATCH /api/drivers/{id}/location/
    """

    id               = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # Only transporters should own vehicles — enforce in serializer/view
    owner            = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="vehicles")

    truck_type       = models.CharField(max_length=50)                        # e.g. "Cold Chain", "Open Bed"
    max_capacity     = models.DecimalField(max_digits=5, decimal_places=2)    # in Tonnes
    plate_number     = models.CharField(max_length=20, blank=True)

    # Live GPS position — updated frequently by the mobile app
    current_location = models.PointField(srid=4326)
    is_available     = models.BooleanField(default=True)

    last_updated     = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name    = "Vehicle"
        verbose_name_plural = "Vehicles"

    def __str__(self):
        return f"{self.truck_type} ({self.plate_number}) — {self.owner.user.full_name}"


# ══════════════════════════════════════════════════════════════════════════════
#  TRIP  (the actual delivery — links a Farm harvest to a Vehicle)
# ══════════════════════════════════════════════════════════════════════════════

class Trip(models.Model):
    """
    Created when a driver accepts a farm harvest job.
    Tracks the full lifecycle from pickup to delivery.
    weather_risk_score is calculated by your Rescheduling Engine
    and updated automatically as conditions change.
    """

    STATUS_CHOICES = [
        ("PENDING",       "Pending"),
        ("EN_ROUTE",      "En Route to Farm"),
        ("LOADING",       "Loading"),
        ("IN_TRANSIT",    "In Transit to Market"),
        ("COMPLETED",     "Delivered"),
        ("WEATHER_DELAY", "Delayed by Weather"),
        ("CANCELLED",     "Cancelled"),
    ]

    id                 = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    farm               = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name="trips")
    vehicle            = models.ForeignKey(Vehicle, on_delete=models.SET_NULL, null=True, related_name="trips")

    status             = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")

    # 0 = no risk, 100 = do not travel. Computed from NiMet + Tomorrow.io + farmer reports.
    weather_risk_score = models.IntegerField(default=0)

    scheduled_at       = models.DateTimeField()
    started_at         = models.DateTimeField(null=True, blank=True)   # when driver left depot
    delivered_at       = models.DateTimeField(null=True, blank=True)   # when goods arrived

    # Optional: distance in km, used for driver pay calculation
    estimated_distance_km = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)

    created_at         = models.DateTimeField(auto_now_add=True)
    updated_at         = models.DateTimeField(auto_now=True)

    class Meta:
        ordering        = ["-scheduled_at"]
        verbose_name    = "Trip"
        verbose_name_plural = "Trips"

    def __str__(self):
        return f"Trip: {self.farm.crop_name} → {self.farm.destination} [{self.status}]"

    @property
    def is_high_risk(self):
        """Convenience flag used in alert logic."""
        return self.weather_risk_score >= 60

