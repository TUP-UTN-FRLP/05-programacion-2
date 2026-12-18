"""URLs de la app habitaciones.

La portada ("") pasó a reservas porque combina datos de las tres apps (D-56).
"""

from django.urls import path

from . import views

app_name = "habitaciones"

urlpatterns = [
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
    path("precios/", views.listar_temporadas, name="listar_temporadas"),
    path("precios/nueva/", views.crear_temporada, name="crear_temporada"),
    path("precios/<int:pk>/editar/", views.editar_temporada, name="editar_temporada"),
    path("precios/<int:pk>/eliminar/", views.eliminar_temporada, name="eliminar_temporada"),
]
