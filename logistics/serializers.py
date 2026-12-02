from rest_framework import serializers
from .models import Vehicle, Trip
from farms.fields import GeoJSONPointField

class VehicleSerializer(serializers.ModelSerializer):
    owner_name = serializers.CharField(source="owner.user.full_name", read_only=True)
    current_location = GeoJSONPointField()

    class Meta:
        model = Vehicle
        fields = [
            "id", "owner", "owner_name", "truck_type", "max_capacity",
            "plate_number", "current_location", "is_available", "last_updated",
        ]

        read_only_fields = ["id", "owner", "last_updated"]

    def validate_max_capacity(self, value):
        if value <= 0:
            raise serializers.ValidationError("Truck capacity must be greater than zero.")
        return value

class TripSerializer(serializers.ModelSerializer):
    crop_name = serializers.CharField(source="farm.crop_name", read_only=True)
    is_high_risk = serializers.BooleanField(read_only=True)

    class Meta:
        model = Trip
        fields = [
            "id", "farm", "crop_name", "vehicle",
            "status", "weather_risk_score", "is_high_risk",
            "scheduled_at", "started_at", "delivered_at",
            "estimated_distance_km", "created_at", "updated_at",
        ]

        read_only_fields = [
            "id", "farm", "vehicle", "weather_risk_score", "scheduled_at",
            "started_at", "delivered_at", "estimated_distance_km",
            "created_at", "updated_at",
        ]
