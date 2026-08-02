from rest_framework import permissions, viewsets
from .models import Vehicle, Trip
from .serializers import VehicleSerializer, TripSerializer

class IsTransporterOwnerOrReadOnly(permissions.BasePermission):

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        profile = getattr(request.user, "profile", None)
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
        return Vehicle.objects.select_related("owner__user").all()

    def perform_create(self, serializer):

        serializer.save(owner=self.request.user.profile)

class TripViewSet(viewsets.ModelViewSet):

    serializer_class = TripSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["status", "farm", "vehicle"]

    def get_queryset(self):
        return Trip.objects.select_related("farm", "vehicle").all()
