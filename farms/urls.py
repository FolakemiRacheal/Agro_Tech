from rest_framework.routers import DefaultRouter
from .views import FarmViewSet

router = DefaultRouter()
router.register("", FarmViewSet, basename="farm")

urlpatterns = router.urls

from django.urls import path

# Import the view functions we wrote in views.py
from .views import (
    post_harvest,       
    list_harvests,   
    harvest_details,    
    delete_harvest, 
)

# urlpatterns is the required variable name — Django looks for this list
urlpatterns = [
    path("create/", post_harvest,   name="post_harvest"),
    path("list/",list_harvests, name="list_harvest"),

    path("<uuid:pk>/", harvest_details,name="harvest_details"),
    path( "<uuid:pk>/delete/", delete_harvest, name="delete_harvest"),
]