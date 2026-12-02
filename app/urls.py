from django.contrib import admin
from django.http import JsonResponse
from django.urls import path, include
from django.conf import settings
from django.views.generic import TemplateView
from django.views.static import serve
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

def health(request):
    return JsonResponse({"status": "ok"})

urlpatterns = [
    path("", TemplateView.as_view(template_name="harvestlink/index.html"), name="harvestlink"),
    path(
        "service-worker.js",
        serve,
        {"document_root": str(settings.BASE_DIR / "static" / "harvestlink"), "path": "service-worker.js"},
        name="harvestlink-service-worker",
    ),
    path("health", health, name="health"),
    path("admin/", admin.site.urls),

    path("api/ums/", include("ums.urls")),
    path("api/auth/", include("ums.auth_urls")),
    path("api/farms/", include("farms.urls")),
    path("api/logistics/", include("logistics.urls")),
    path("api/", include("farms.api_urls")),

    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]
