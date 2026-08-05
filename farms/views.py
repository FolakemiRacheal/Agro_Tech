from rest_framework import permissions, viewsets, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.decorators import api_view,permission_classes
from .models import Farm, Profile
from .serializers import FarmSerializer, FarmDetailSerializer
from .weather import get_weather_risk

class IsFarmerOwnerOrReadOnly(permissions.BasePermission):

    def has_permission(self, request, view):

        if request.method in permissions.SAFE_METHODS:
            return True

        profile = getattr(request.user, "profile", None)
        return bool(profile and profile.role == "farmer")

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True

        return obj.farmer.user_id == request.user.id

class FarmViewSet(viewsets.ModelViewSet):

    serializer_class = FarmSerializer
    permission_classes = [permissions.IsAuthenticated, IsFarmerOwnerOrReadOnly]
    filterset_fields = ["status", "crop_name"]

    def get_queryset(self):

        return Farm.objects.select_related("farmer__user").all()

    def perform_create(self, serializer):

        serializer.save(farmer=self.request.user.profile)

@api_view(["POST"])
@permission_classes([IsAuthenticated])

def post_harvest(request):
    try:
        farmer_profile = request.user.profile
    except Profile.DoesNotExist:
        return Response(
            {"success": False, "message": "User profile not found. Please complete registration."},
            status=status.HTTP_400_BAD_REQUEST
        )
    if farmer_profile.role != Profile.FARMER:
        return Response(
            {
            "succes":False,
            "message": "Only Farmers can post for Harvest"
            },
            status=status.HTTP_403_FORBIDDEN
        )

    serializer = FarmSerializer(
        data = request.data, context = {"farmer": farmer_profile})

    if not serializer.is_valid():
        return Response({
            "success": False,
            "message": "Please fix the errors below.",
            "errors": serializer.errors
        },
            status=status.HTTP_400_BAD_REQUEST)
    farm = serializer.save()

    weather = get_weather_risk(location=farm.location, date=farm.harvest_date)
    response_data = FarmDetailSerializer(farm).data
    return Response({
        "success": True,
        "message": _build_success_message(weather),
        "farm": response_data,
        "weather": weather,
    }, status=status.HTTP_201_CREATED)


def _success_message(weather):
    risk_level = weather.get("risk_level", "Low")

    messages = {
        "High": "⛈️ Harvest posted! High rain risk detected — reschedule recommended.",
        "Medium": "🌥️ Harvest posted! Moderate weather risk. Monitor conditions closely.",
        "Low":    "☀️ Harvest posted! Weather looks clear. Drivers are being notified.",
    }

    return messages.get(risk_level, ["Low"])

# GET ALL HARVEST POSTED BY THE FARMER
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def list_harvests(request):

    try:
        farmer_profile = request.user.profile
    except Profile.DoesNotExist:
        return Response(
            {"success": False, "message": "Profile not found."},
            status=status.HTTP_400_BAD_REQUEST
        )
    if farmer_profile != Profile.FARMER:
        return Response({
            "success": False,
            "message": "Only Farmer allow to access these endpoint"
        })

    farms = farmer_profile.farms.all()

    status_filter = request.query_params.get("status")
    if status_filter:
        farms = filter(status_filter)

    farms = farms.order_by("created_at")
    serializer = FarmDetailSerializer(farms, many=True) 
    return Response({
        "success": True,
        "count": farms.count(),
        "farms": serializer.data,
    })

# ═══════════════════════════════════════════════════════════════
#  GET / UPDATE ONE HARVEST  —  GET/PATCH /api/farms/<id>/
# ═══════════════════════════════════════════════════════════════
# @api_view(["GET","PATCH"])
# @permission_classes([IsAuthenticated])
# def harvest_details(request, pk):