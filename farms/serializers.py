from rest_framework import serializers
from django.utils import timezone
import datetime
from .models import Farm, WeatherReport


class FarmSerializer(serializers.ModelSerializer):
    farmer_name = serializers.CharField(source="farmer.user.full_name", read_only=True)

    class Meta:
        model = Farm
        fields = [
            "id", "farmer", "farmer_name",
            "crop_name", "harvest_quantity", "harvest_date",
            "status", "pickup_time", "destination", "notes", "location",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "farmer", "status", "created_at", "updated_at"]

    def validate_crop_name(self, value):
        if not value.strip():
            raise serializers.ValidationError("Crop name cannot be empty.")
        if len(value) < 3:
            raise serializers.ValidationError("Crop name must be a valid name.")
        return value.title()

    def validate_harvest_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError("Harvest quantity must be greater than zero.")
        if value > 10000:
            raise serializers.ValidationError("Harvest quantity must not be more than 10,000 tonnes.")
        return value

    def validate_harvest_date(self, value):
        today = timezone.now().date()
        if value < today:
            raise serializers.ValidationError("Harvest date cannot be in the past.")
        max_future = today + datetime.timedelta(days=180)
        if value > max_future:
            raise serializers.ValidationError("Harvest date cannot be more than 6 months away.")
        return value

    def validate_destination(self, value):
        value = value.strip()
        if value and len(value) < 3:
            raise serializers.ValidationError("Please enter a valid destination market name.")
        return value

    def validate(self, attrs):
        pickup_time = attrs.get("pickup_time")
        harvest_date = attrs.get("harvest_date")
        if pickup_time and harvest_date:
            if pickup_time.date() < harvest_date:
                raise serializers.ValidationError(
                    {"pickup_time": "Pickup time cannot be before the harvest date."}
                )
        return attrs

    def create(self, validated_data):
        farmer = self.context["farmer"]
        return Farm.objects.create(farmer=farmer, **validated_data)


class FarmDetailSerializer(serializers.ModelSerializer):
    farmer_name = serializers.CharField(source="farmer.user.full_name", read_only=True)
    farmer_phone = serializers.CharField(source="farmer.phone", read_only=True)
    weather_risk_score = serializers.SerializerMethodField()

    class Meta:
        model = Farm
        fields = [
            "id", "farmer_name", "farmer_phone", "crop_name", "harvest_quantity",
            "pickup_time", "harvest_date", "location", "destination", "notes",
            "status", "weather_risk_score", "created_at", "updated_at",
        ]

    def get_weather_risk_score(self, obj):
        latest_trip = obj.trips.order_by("-scheduled_at").first()
        return latest_trip.weather_risk_score if latest_trip else None


class WeatherReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = WeatherReport
        fields = [
            "id",
            "location",
            "location_name",
            "weather",
            "road_status",
            "reported_at",
        ]
        read_only_fields = ["id", "reported_at"]

    def validate_weather(self, value):
        valid_conditions = [c[0] for c in WeatherReport.WEATHER_CHOICES]
        if value not in valid_conditions:
            raise serializers.ValidationError(
                f"Invalid condition. Must be one of: {', '.join(valid_conditions)}"
            )
        return value

    def validate_road_status(self, value):
        valid_status = [c[0] for c in WeatherReport.ROAD_CHOICES]
        if value not in valid_status:
            raise serializers.ValidationError("Invalid road status.")
        return value

    def validate_location_name(self, value):
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError("Please enter a valid location name.")
        return value

    def create(self, validated_data):
        reporter = self.context["reporter"]
        return WeatherReport.objects.create(farmer=reporter, **validated_data)


class WeatherReportReaderSerializer(serializers.ModelSerializer):
    reporter_name = serializers.CharField(source="farmer.user.full_name", read_only=True)
    weather_display = serializers.CharField(source="get_weather_display", read_only=True)
    road_status_display = serializers.CharField(source="get_road_status_display", read_only=True)

    class Meta:
        model = WeatherReport
        fields = [
            "id",
            "reporter_name",
            "location_name",
            "weather",
            "weather_display",
            "road_status",
            "road_status_display",
            "reported_at",
        ]


class MyHarvestSerializer(serializers.ModelSerializer):
    weather_risk = serializers.SerializerMethodField()
    driver_name = serializers.SerializerMethodField()
    trip_status = serializers.SerializerMethodField()

    class Meta:
        model = Farm
        fields = [
            "id",
            "harvest_quantity",
            "crop_name",
            "harvest_date",
            "pickup_time",
            "destination",
            "status",
            "weather_risk",
            "driver_name",
            "trip_status",
            "created_at",
        ]

    def get_weather_risk(self, obj):
        latest_trip = obj.trips.order_by("-scheduled_at").first()
        if not latest_trip:
            return None
        score = latest_trip.weather_risk_score
        if score >= 60:
            return "high"
        elif score >= 40:
            return "medium"
        return "low"

    def get_driver_name(self, obj):
        latest_trip = obj.trips.order_by("-scheduled_at").first()
        if not latest_trip or not latest_trip.vehicle:
            return None
        return latest_trip.vehicle.owner.user.full_name

    def get_trip_status(self, obj):
        latest_trip = obj.trips.order_by("-scheduled_at").first()
        if not latest_trip:
            return None
        return latest_trip.get_status_display()
