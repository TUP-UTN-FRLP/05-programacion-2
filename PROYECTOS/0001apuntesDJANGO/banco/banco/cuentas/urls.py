from django.urls import path
from . import views


urlpatterns = [
    path("", views.inicio, name="cuentas_inicio"),
    path("saludo/", views.saludo, name="cuentas_saludo"),
]
