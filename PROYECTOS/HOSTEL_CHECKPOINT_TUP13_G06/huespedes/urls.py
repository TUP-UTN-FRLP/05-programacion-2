"""URLs de la app huespedes."""

from django.urls import path

from . import views

app_name = "huespedes"

urlpatterns = [
    path("huespedes/", views.listar_huespedes, name="listar_huespedes"),
    path("huespedes/nuevo/", views.crear_huesped, name="crear_huesped"),
    path("huespedes/<int:pk>/", views.detalle_huesped, name="detalle_huesped"),
    path("huespedes/<int:pk>/editar/", views.editar_huesped, name="editar_huesped"),
    path("huespedes/<int:pk>/baja/", views.dar_de_baja_huesped, name="dar_de_baja_huesped"),
    path("huespedes/<int:pk>/reactivar/", views.reactivar_huesped, name="reactivar_huesped"),
]
