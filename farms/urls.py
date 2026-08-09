from django.urls import path
from .views import post_harvest, list_harvests, harvest_details, delete_harvest, weather_reports, my_harvests

urlpatterns = [
    path("create/", post_harvest, name="post_harvest"),
    path("list/", list_harvests, name="list_harvests"),
    path("mine/", my_harvests, name="my_harvests"),
    path("weather-reports/", weather_reports, name="weather_reports"),
    path("<uuid:pk>/", harvest_details, name="harvest_details"),
    path("<uuid:pk>/delete/", delete_harvest, name="delete_harvest"),
]
