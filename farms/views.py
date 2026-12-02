from datetime import timedelta

from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db.models import Q
from django.utils import timezone
from rest_framework import permissions, viewsets, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes

from .models import Farm, WeatherReport
from ums.models import Profile
from .serializers import FarmSerializer, FarmDetailSerializer, WeatherReportSerializer, MyHarvestSerializer
from .weather import get_weather_risk
from .notifications import notify_profile
from logistics.models import Vehicle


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
        queryset = Farm.objects.select_related("farmer__user")
        try:
            profile = self.request.user.profile
        except Profile.DoesNotExist:
            return queryset.none()
        if profile.role == Profile.FARMER:
            return queryset.filter(farmer=profile)
        if profile.role == Profile.COOPERATIVE:
            member_ids = profile.owned_cooperatives.values_list("members__pk", flat=True)
            return queryset.filter(farmer__in=member_ids).distinct()
        return queryset.none()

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
            status=status.HTTP_400_BAD_REQUEST,
        )

    if farmer_profile.role != Profile.FARMER:
        return Response(
            {"success": False, "message": "Only farmers can post a harvest."},
            status=status.HTTP_403_FORBIDDEN,
        )

    serializer = FarmSerializer(data=request.data, context={"farmer": farmer_profile})
    if not serializer.is_valid():
        return Response(
            {"success": False, "message": "Please fix the errors below.", "errors": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    farm = serializer.save()
    weather = get_weather_risk(location=farm.location, date=farm.harvest_date)
    return Response(
        {
            "success": True,
            "message": _build_success_message(weather),
            "farm": FarmDetailSerializer(farm).data,
            "weather": weather,
        },
        status=status.HTTP_201_CREATED,
    )


def _build_success_message(weather):
    risk_level = weather.get("risk_level", "Low")
    messages = {
        "High": "⛈️ Harvest posted! High rain risk detected — reschedule recommended.",
        "Medium": "🌥️ Harvest posted! Moderate weather risk. Monitor conditions closely.",
        "Low": "☀️ Harvest posted! Weather looks clear. Drivers are being notified.",
    }
    return messages.get(risk_level, messages["Low"])


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def list_harvests(request):
    try:
        farmer_profile = request.user.profile
    except Profile.DoesNotExist:
        return Response(
            {"success": False, "message": "Profile not found."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if farmer_profile.role != Profile.FARMER:
        return Response(
            {"success": False, "message": "Only farmers can access this endpoint."},
            status=status.HTTP_403_FORBIDDEN,
        )

    farms = farmer_profile.farms.all()

    status_filter = request.query_params.get("status")
    if status_filter:
        farms = farms.filter(status=status_filter)

    farms = farms.order_by("-created_at")
    serializer = FarmDetailSerializer(farms, many=True)
    return Response({"success": True, "count": farms.count(), "farms": serializer.data})


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def harvest_details(request, pk):
    try:
        farm = Farm.objects.get(pk=pk, farmer=request.user.profile)
    except Farm.DoesNotExist:
        return Response(
            {"success": False, "message": "Harvest not found."},
            status=status.HTTP_404_NOT_FOUND,
        )

    if request.method == "GET":
        return Response({"success": True, "farm": FarmDetailSerializer(farm).data})

    serializer = FarmSerializer(
        farm, data=request.data, partial=True, context={"farmer": request.user.profile}
    )
    if not serializer.is_valid():
        return Response(
            {"success": False, "errors": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    farm_updated = serializer.save()
    weather = {}
    if "pickup_time" in request.data:
        weather = get_weather_risk(location=farm_updated.location, date=farm_updated.harvest_date)

    return Response(
        {
            "success": True,
            "message": "Harvest updated successfully.",
            "farm": FarmDetailSerializer(farm_updated).data,
            "weather": weather,
        }
    )


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def delete_harvest(request, pk):
    try:
        farm = Farm.objects.get(pk=pk, farmer=request.user.profile)
    except Farm.DoesNotExist:
        return Response(
            {"success": False, "message": "Harvest not found."},
            status=status.HTTP_404_NOT_FOUND,
        )

    if farm.status == "in_transit":
        return Response(
            {"success": False, "message": "Cannot cancel a harvest that is already in transit. Call the driver."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    farm.status = "cancelled"
    farm.save(update_fields=["status", "updated_at"])
    return Response({"success": True, "message": "Harvest cancelled successfully."})


@api_view(["POST", "GET"])
@permission_classes([IsAuthenticated])
def weather_reports(request):
    if request.method == "POST":
        try:
            reporter_profile = request.user.profile
        except Profile.DoesNotExist:
            return Response(
                {"success": False, "message": "User not found."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = WeatherReportSerializer(data=request.data, context={"reporter": reporter_profile})
        if not serializer.is_valid():
            return Response(
                {"success": False, "message": "Please fix the errors below.", "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        report = serializer.save()
        nearby_negative_count = _count_nearby_negative_reports(report.location)
        if nearby_negative_count >= 5:
            nearby_vehicles = Vehicle.objects.filter(
                current_location__distance_lte=(report.location, D(km=50)),
                is_available=True,
            ).select_related("owner__user")
            for vehicle in nearby_vehicles:
                notify_profile(
                    vehicle.owner,
                    "Weather risk near your route",
                    f"{nearby_negative_count} local reports indicate rain or flooding near "
                    f"{report.location_name or 'your route'}. Check conditions before dispatch.",
                    severity="high",
                )
        return Response(
            {
                "success": True,
                "message": _build_report_response_message(nearby_negative_count),
                "report": WeatherReportSerializer(report).data,
            },
            status=status.HTTP_201_CREATED,
        )

    lon = request.query_params.get("lon")
    lat = request.query_params.get("lat")
    radius_km = request.query_params.get("radius_km", 50)

    if not lon or not lat:
        return Response(
            {"success": False, "message": "Provide valid ?lat= and ?lon= query parameters."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        lat = float(lat)
        lon = float(lon)
        radius_km = float(radius_km)
    except ValueError:
        return Response(
            {"success": False, "message": "lat, lon and radius_km must be numbers."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    center_point = Point(lon, lat, srid=4326)
    six_hours_ago = timezone.now() - timedelta(hours=6)

    reports = WeatherReport.objects.filter(
        location__distance_lte=(center_point, D(km=radius_km)),
        reported_at__gte=six_hours_ago,
    ).order_by("-reported_at")

    serializer = WeatherReportSerializer(reports, many=True)
    return Response({"success": True, "count": reports.count(), "reports": serializer.data})


def _count_nearby_negative_reports(location, radius_km=50, hours=6):
    cutoff = timezone.now() - timedelta(hours=hours)
    count = WeatherReport.objects.filter(
        location__distance_lte=(location, D(km=radius_km)),
        reported_at__gte=cutoff,
    ).filter(Q(weather__in=["rain", "flood", "storm"]) | Q(road_status="blocked"))
    count = count.values("farmer_id").distinct().count()
    return count


def _build_report_response_message(nearby_count):
    if nearby_count >= 5:
        return (
            f"⚠️ Report submitted! {nearby_count} farmers in your area have reported "
            f"bad conditions. This route is now flagged as HIGH RISK — "
            f"trucks in this area have been notified."
        )
    elif nearby_count >= 3:
        return (
            f"🌧️ Report submitted! {nearby_count} farmers nearby have also reported "
            f"bad weather. Drivers are being warned."
        )
    return (
        "✅ Report submitted! Your local update helps trucks near you "
        "make safer decisions. Thank you."
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_harvests(request):
    try:
        farmer_profile = request.user.profile
    except Profile.DoesNotExist:
        return Response(
            {"success": False, "message": "Profile not found."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if farmer_profile.role != Profile.FARMER:
        return Response(
            {"success": False, "message": "Only farmers can access this."},
            status=status.HTTP_403_FORBIDDEN,
        )

    farms = farmer_profile.farms.all()

    status_filter = request.query_params.get("status")
    if status_filter:
        farms = farms.filter(status=status_filter)

    risk_filter = request.query_params.get("risk")
    if risk_filter == "high":
        farms = farms.filter(trips__weather_risk_score__gte=60)
    elif risk_filter == "medium":
        farms = farms.filter(trips__weather_risk_score__gte=40, trips__weather_risk_score__lt=60)

    farms = farms.order_by("-created_at")
    serializer = MyHarvestSerializer(farms, many=True)

    summary = {
        "total": farms.count(),
        "posted": farms.filter(status="posted").count(),
        "matched": farms.filter(status="matched").count(),
        "in_transit": farms.filter(status="in_transit").count(),
        "delivered": farms.filter(status="delivered").count(),
        "cancelled": farms.filter(status="cancelled").count(),
    }

    return Response({"success": True, "summary": summary, "farms": serializer.data})
