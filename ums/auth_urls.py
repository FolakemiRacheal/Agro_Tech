from django.urls import path

from .views import login, register

urlpatterns = [
    path("register/", register, name="api-register"),
    path("login/", login, name="api-login"),
]
