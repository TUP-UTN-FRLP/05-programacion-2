"""URLs de la app habitaciones."""

from django.urls import path

from . import views

app_name = "habitaciones"

urlpatterns = [
    path("", views.portada, name="portada"),
    path("catalogo/", views.catalogo, name="catalogo"),
    path("catalogo/<int:pk>/", views.detalle_habitacion, name="detalle_habitacion"),
    path("habitaciones/", views.listar_habitaciones, name="listar_habitaciones"),
    path("habitaciones/nueva/", views.crear_habitacion, name="crear_habitacion"),
    path("habitaciones/<int:pk>/editar/", views.editar_habitacion, name="editar_habitacion"),
    path("habitaciones/<int:pk>/baja/", views.dar_de_baja_habitacion, name="dar_de_baja_habitacion"),
    path("habitaciones/<int:pk>/reactivar/", views.reactivar_habitacion, name="reactivar_habitacion"),
    path("comodidades/", views.listar_comodidades, name="listar_comodidades"),
    path("comodidades/nueva/", views.crear_comodidad, name="crear_comodidad"),
    path("comodidades/<int:pk>/editar/", views.editar_comodidad, name="editar_comodidad"),
    path("comodidades/<int:pk>/eliminar/", views.eliminar_comodidad, name="eliminar_comodidad"),
]
