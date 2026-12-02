from django.db import transaction
from django.db.models import Q
from django.core.exceptions import ObjectDoesNotExist
from rest_framework import permissions, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from django.utils import timezone
from ums.models import Profile
from .models import Vehicle, Trip
from .serializers import VehicleSerializer, TripSerializer

class IsTransporterOwnerOrReadOnly(permissions.BasePermission):

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        try:
            profile = request.user.profile
        except ObjectDoesNotExist:
            profile = None
        return bool(profile and profile.role == "transporter")

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.owner.user_id == request.user.id

class VehicleViewSet(viewsets.ModelViewSet):

    serializer_class = VehicleSerializer
    permission_classes = [permissions.IsAuthenticated, IsTransporterOwnerOrReadOnly]
    filterset_fields = ["is_available", "truck_type"]

    def get_queryset(self):
        try:
            profile = self.request.user.profile
        except ObjectDoesNotExist:
            profile = None
        if profile is None or profile.role != Profile.TRANSPORTER:
            return Vehicle.objects.none()
        return Vehicle.objects.select_related("owner__user").filter(owner=profile)

    def perform_create(self, serializer):

        serializer.save(owner=self.request.user.profile)

class TripViewSet(viewsets.ModelViewSet):

    serializer_class = TripSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["status", "farm", "vehicle"]
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        try:
            profile = self.request.user.profile
        except ObjectDoesNotExist:
            profile = None
        if profile is None:
            return Trip.objects.none()
        return Trip.objects.select_related("farm", "vehicle").filter(
            Q(farm__farmer=profile) | Q(vehicle__owner=profile)
        ).distinct()

    def partial_update(self, request, *args, **kwargs):
        trip = self.get_object()
        try:
            profile = request.user.profile
        except ObjectDoesNotExist:
            profile = None
        if profile is None:
            return Response({"detail": "Complete your profile first."}, status=status.HTTP_403_FORBIDDEN)
        if not trip.vehicle_id or trip.vehicle.owner_id != profile.pk:
            return Response(
                {"detail": "Only the assigned transporter can update trip status."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if set(request.data) != {"status"}:
            raise ValidationError({"status": "Only the trip status can be updated here."})
        transitions = {
            "PENDING": {"EN_ROUTE", "WEATHER_DELAY", "CANCELLED"},
            "EN_ROUTE": {"LOADING", "WEATHER_DELAY", "CANCELLED"},
            "LOADING": {"IN_TRANSIT", "WEATHER_DELAY"},
            "IN_TRANSIT": {"COMPLETED", "WEATHER_DELAY"},
            "WEATHER_DELAY": {"EN_ROUTE", "CANCELLED"},
        }
        new_status = request.data["status"]
        if new_status not in transitions.get(trip.status, set()):
            raise ValidationError({"status": f"Cannot move trip from {trip.status} to {new_status}."})
        with transaction.atomic():
            trip.status = new_status
            now = timezone.now()
            if new_status in {"EN_ROUTE", "IN_TRANSIT"} and trip.started_at is None:
                trip.started_at = now
            if new_status == "COMPLETED":
                trip.delivered_at = now
            trip.save()
            if new_status == "IN_TRANSIT":
                trip.farm.status = "in_transit"
                trip.farm.save(update_fields=["status", "updated_at"])
            elif new_status == "COMPLETED":
                trip.farm.status = "delivered"
                trip.farm.save(update_fields=["status", "updated_at"])
                trip.vehicle.is_available = True
                trip.vehicle.save(update_fields=["is_available", "last_updated"])
            elif new_status == "CANCELLED":
                trip.farm.status = "posted"
                trip.farm.save(update_fields=["status", "updated_at"])
                trip.vehicle.is_available = True
                trip.vehicle.save(update_fields=["is_available", "last_updated"])
        return Response(TripSerializer(trip).data)
