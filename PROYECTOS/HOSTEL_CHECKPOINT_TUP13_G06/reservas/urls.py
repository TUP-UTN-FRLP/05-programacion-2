"""URLs de la app reservas.

Cuatro rutas de gestión (todas con login): listado, alta, detalle y cancelación.
Las apps base solo las nombran desde templates, nunca desde Python.
"""

from django.urls import path

from . import views

app_name = "reservas"

urlpatterns = [
    path("reservas/", views.listar_reservas, name="listar_reservas"),
    path("reservas/nueva/", views.crear_reserva, name="crear_reserva"),
    path("reservas/<int:pk>/", views.detalle_reserva, name="detalle_reserva"),
    path("reservas/<int:pk>/cancelar/", views.cancelar_reserva, name="cancelar_reserva"),
]
