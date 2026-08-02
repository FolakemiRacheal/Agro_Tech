from rest_framework import permissions, viewsets
from .models import Farm
from .serializers import FarmSerializer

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
