from django.urls import path
from . import views

urlpatterns = [
    path("", views.venta_lista, name="ventas_inicio"),
    path("nueva/", views.venta_crear, name="ventas_crear"),
    path("<int:pk>/", views.venta_detalle, name="ventas_detalle"),
]