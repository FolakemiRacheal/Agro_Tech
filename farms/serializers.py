from rest_framework import serializers
from django.utils import timezone
import datetime
from .models import Farm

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
                raise ValueError("crop name can not be empty")
            
            if len(value) < 3:
                        raise ValueError("crop name be a valid name") 

            return self.title()

        def validate_harvest_quantity(self, value):
            if value <= 0:
                raise ValueError("Harvest quantity must be greater than zero")

            if value > 10000:
                raise ValueError("Harvest quantity must not be more than 10,000 tonnes")

            return value

        def validate_harvest_date(self, value):
            today = timezone.now().date()

            if value < today:
                raise serializers.ValidationError("Harvest date cannot be in the past.")

            max_future = today + datetime.timedelta(days=180)
            if value > max_future:
                raise serializers.ValidationError("Harvest date cannot be more than 6months")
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
                    raise serializers.ValidationError({"pickup_time": "Pickup time cannot be before the harvest date."})

                return attrs

            def create(self, validated_data):
                farmer = self.context["farmer"] #linked to farmer profile
                farm = Farm.object.create(farmer=farmer, **validated_data) #link to all validated form field

                return farm

class FarmDetailSerializer(serializers.ModelSerializer):
    farmer_name = serializers.CharField(source="farmer.user.full_name", read_only=True)
    farmer_phone = serializers.CharField(source = "farmer.phone",read_only = True)
    weather_risk_score = serializers.SerializerMethodField()

    class Meta:
        model = Farm
        fields = [
            "id", "farmer_name","farmer_phone", "crop_name", "harvest_quantity", "pickup_time", "harvest_date", "location", "destination", "notes", "status", "weather_risk_score", "created_at", "updated_at"

        ]

    def get_weather_risk_score(self, obj):
        latest_trip = obj.trips.order_by("-scheduled_at").first()
        return latest_trip.weather_risk_score if latest_trip else None   
