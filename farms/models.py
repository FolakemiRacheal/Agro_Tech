import uuid
from datetime import time
from django.contrib.gis.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
from django.utils import timezone
from decimal import Decimal
from ums.models import Profile


class Farm(models.Model):

    STATUS = [
        ("posted", "Posted"),
        ("matched", "Driver Matched"),
        ("in_transit", "In Transit"),
        ("delivered", "Delivered"),
        ("cancelled", "Cancelled"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farmer = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="farms")
    crop_name = models.CharField(max_length=100)
    harvest_quantity = models.DecimalField(max_digits=10, decimal_places=2)
    quantity_unit = models.CharField(max_length=30, default="tonnes")
    location_name = models.CharField(max_length=120, blank=True)
    harvest_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS, default="posted")
    pickup_time = models.DateTimeField(null=True, blank=True)
    destination = models.CharField(max_length=200, blank=True)
    notes = models.TextField(blank=True)
    location = models.PointField(srid=4326)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Farm Harvest"
        verbose_name_plural = "Farm Harvests"

    def __str__(self):
        return f"{self.crop_name} — {self.farmer.user.full_name} ({self.status})"


class WeatherReport(models.Model):
    WEATHER_CHOICES = [
        ("sunny", "Sunny And Clear"),
        ("cloudy", "Cloudy But Dry"),
        ("rain", "Light Rain"),
        ("storm", "Heavy Storm"),
        ("fog", "Foggy / Poor Visibility"),
        ("flood", "Road Flooded"),
    ]

    ROAD_CHOICES = [
        ("good", "Road is Clear"),
        ("muddy", "Road is Muddy but still ok for drivers"),
        ("blocked", "Road is Blocked / Flooded"),
    ]

    farmer = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="weather_reports")
    location = models.PointField(srid=4326)
    weather = models.CharField(max_length=20, choices=WEATHER_CHOICES)
    location_name = models.CharField(max_length=100, blank=True)
    road_status = models.CharField(max_length=20, choices=ROAD_CHOICES)
    reported_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-reported_at"]
        verbose_name = "Weather Report"

    def __str__(self):
        return f"{self.farmer.user.full_name} - {self.get_weather_display()} at {self.location_name}"

    @property
    def is_negative(self):
        return self.weather in ["rain", "storm", "flood"]


class LaborRequest(models.Model):
    STATUS_CHOICES = [
        ("open", "Open"),
        ("filled", "Filled"),
        ("cancelled", "Cancelled"),
    ]

    farmer = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="labor_requests")
    farm = models.ForeignKey(
        Farm, on_delete=models.CASCADE, related_name="labor_requests", null=True, blank=True
    )
    workers_needed = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    daily_pay = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    start_date = models.DateField()
    start_time = models.TimeField(default=time(hour=8))
    duration_days = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    skills = models.CharField(max_length=250, blank=True)
    accepted_workers = models.ManyToManyField(
        Profile, blank=True, related_name="accepted_labor_requests"
    )
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="open")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start_date", "-created_at"]


class Order(models.Model):
    STATUS_CHOICES = [
        ("placed", "Placed"),
        ("confirmed", "Confirmed"),
        ("fulfilled", "Fulfilled"),
        ("cancelled", "Cancelled"),
    ]

    buyer = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="orders")
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name="orders")
    quantity = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    unit_price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))],
    )
    delivery_point = models.CharField(max_length=200)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="placed")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Alert(models.Model):
    SEVERITY_CHOICES = [
        ("info", "Information"),
        ("warning", "Warning"),
        ("high", "High risk"),
        ("success", "Success"),
    ]

    recipient = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="alerts")
    title = models.CharField(max_length=160)
    message = models.TextField()
    severity = models.CharField(max_length=10, choices=SEVERITY_CHOICES, default="info")
    related_farm = models.ForeignKey(
        Farm, on_delete=models.CASCADE, null=True, blank=True, related_name="alerts"
    )
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]


class Cooperative(models.Model):
    name = models.CharField(max_length=160)
    owner = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="owned_cooperatives")
    members = models.ManyToManyField(Profile, blank=True, related_name="cooperatives")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
