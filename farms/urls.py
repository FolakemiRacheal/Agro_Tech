from rest_framework.routers import DefaultRouter
from .views import FarmViewSet

router = DefaultRouter()
router.register("", FarmViewSet, basename="farm")

urlpatterns = router.urls




















# urls.py — Farm / Harvest URL Routes
# This file maps URL patterns to view functions.
# Every URL listed here becomes a real API endpoint.
#
# These are registered in the main app/urls.py like this:
#   path("api/farms/", include("profile.farm_urls"))
# or directly in profile/urls.py

# path() creates a URL pattern that maps a URL string to a view function
from django.urls import path

# Import the view functions we wrote in views.py
from .views import (
    post_harvest,       # POST — farmer submits a new harvest
    list_my_harvests,   # GET  — farmer sees all their harvests
    harvest_detail,     # GET/PATCH — view or update one harvest
    cancel_harvest,     # DELETE — cancel a harvest
)

# urlpatterns is the required variable name — Django looks for this list
urlpatterns = [

    # POST /api/farms/          → submit new harvest (post_harvest view)
    # GET  /api/farms/          → list this farmer's harvests (list_my_harvests)
    #
    # Both map to the same URL but different HTTP methods.
    # We use separate view functions because the logic is completely different.
    path(
        "",                     # empty string = matches exactly /api/farms/
        post_harvest,           # handles POST
        name="farm-post"        # named URL — useful for reverse() in tests
    ),
    path(
        "list/",                # /api/farms/list/
        list_my_harvests,       # handles GET
        name="farm-list"
    ),

    # GET   /api/farms/<farm_id>/  → get one harvest's full details
    # PATCH /api/farms/<farm_id>/  → update fields (reschedule, add notes, etc.)
    #
    # <uuid:farm_id> tells Django to capture a UUID from the URL and pass it
    # to the view as the 'farm_id' argument.
    # Example: /api/farms/550e8400-e29b-41d4-a716-446655440000/
    path(
        "<uuid:farm_id>/",      # uuid: means Django validates it's a real UUID
        harvest_detail,         # handles GET and PATCH
        name="farm-detail"
    ),

    # DELETE /api/farms/<farm_id>/cancel/  → soft-cancel a harvest
    # Separate URL from detail so DELETE on /<id>/ doesn't accidentally cancel
    path(
        "<uuid:farm_id>/cancel/",
        cancel_harvest,
        name="farm-cancel"
    ),
]