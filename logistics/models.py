import uuid
from django.contrib.gis.db import models

from ums.models import Profile
from farms.models import Farm

class Vehicle(models.Model):

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    owner = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="vehicles")

    truck_type = models.CharField(max_length=50)
    max_capacity = models.DecimalField(max_digits=5, decimal_places=2)
    plate_number = models.CharField(max_length=20, blank=True)

    current_location = models.PointField(srid=4326)
    is_available = models.BooleanField(default=True)

    last_updated = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Vehicle"
        verbose_name_plural = "Vehicles"

    def __str__(self):
        return f"{self.truck_type} ({self.plate_number}) — {self.owner.user.full_name}"

class Trip(models.Model):

    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("EN_ROUTE", "En Route to Farm"),
        ("LOADING", "Loading"),
        ("IN_TRANSIT", "In Transit to Market"),
        ("COMPLETED", "Delivered"),
        ("WEATHER_DELAY", "Delayed by Weather"),
        ("CANCELLED", "Cancelled"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name="trips")

    vehicle = models.ForeignKey(Vehicle, on_delete=models.SET_NULL, null=True, related_name="trips")

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")

    weather_risk_score = models.IntegerField(default=0)

    scheduled_at = models.DateTimeField()
    started_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    estimated_distance_km = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-scheduled_at"]
        verbose_name = "Trip"
        verbose_name_plural = "Trips"

    def __str__(self):
        return f"Trip: {self.farm.crop_name} → {self.farm.destination} [{self.status}]"

    @property
    def is_high_risk(self):

        return self.weather_risk_score >= 60
