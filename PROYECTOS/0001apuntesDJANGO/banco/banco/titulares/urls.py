from django.urls import path
from . import views


urlpatterns = [
    path("", views.inicio, name="titulares_inicio"),
]
