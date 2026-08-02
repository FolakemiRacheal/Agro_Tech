from rest_framework import serializers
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
