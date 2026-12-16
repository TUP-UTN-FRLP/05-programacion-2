from django.urls import path

from . import views

app_name = "movimientos"

urlpatterns = [
    path("", views.movimiento_lista, name="lista"),
    path("nuevo/", views.movimiento_crear, name="crear"),
    path("<int:pk>/", views.movimiento_detalle, name="detalle"),
]