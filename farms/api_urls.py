from django.urls import path

from . import api
from .views import weather_reports

urlpatterns = [
    path("harvests/", api.harvest_collection, name="api-harvests"),
    path("harvests/<uuid:pk>/", api.harvest_detail, name="api-harvest-detail"),
    path("weather-check/", api.weather_check, name="weather-check"),
    path("weather-reports/", weather_reports, name="api-weather-reports"),
    path("drivers/<uuid:pk>/location/", api.update_driver_location, name="driver-location"),
    path("jobs/", api.available_jobs, name="available-jobs"),
    path("jobs/<uuid:pk>/accept/", api.accept_job, name="accept-job"),
    path("labor-requests/", api.labor_requests, name="labor-requests"),
    path("labor-requests/<int:pk>/accept/", api.accept_labor_request, name="accept-labor-request"),
    path("shipments/<uuid:pk>/tracking/", api.shipment_tracking, name="shipment-tracking"),
    path("market-listings/", api.market_listings, name="market-listings"),
    path("orders/", api.orders, name="orders"),
    path("voice-transcribe/", api.voice_transcribe, name="voice-transcribe"),
    path("alerts/", api.alerts, name="alerts"),
    path("cooperatives/", api.cooperatives, name="cooperatives"),
    path("cooperatives/<int:pk>/join/", api.join_cooperative, name="join-cooperative"),
    path("ussd/", api.ussd_callback, name="ussd-callback"),
]
