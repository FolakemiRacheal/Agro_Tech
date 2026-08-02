import uuid
from django.contrib.gis.db import models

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
