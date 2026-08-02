from django.contrib import admin
from django.http import JsonResponse
from django.urls import path, include
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

def health(request):
    return JsonResponse({"status": "ok"})

urlpatterns = [
    path("health", health, name="health"),
    path("admin/", admin.site.urls),

    path("api/ums/", include("ums.urls")),
    path("api/farms/", include("farms.urls")),
    path("api/logistics", include("logistics.urls")),

    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]
