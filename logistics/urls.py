from rest_framework.routers import DefaultRouter
from .views import VehicleViewSet, TripViewSet

router = DefaultRouter()
router.register("vehicles", VehicleViewSet, basename="vehicle")
router.register("trips", TripViewSet, basename="trip")

urlpatterns = router.urls
