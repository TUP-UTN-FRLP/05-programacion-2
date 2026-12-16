from django.urls import path
from . import views

urlpatterns = [
    path("", views.lista_inscripciones, name="inscripciones_inicio"),
    path(
        "editar/<int:pk>/",
        views.editar_inscripcion,
        name="editar_inscripcion",
    ),
    path(
        "eliminar/<int:pk>/",
        views.eliminar_inscripcion,
        name="eliminar_inscripcion",
    ),
    path(
        "asignar-nota/<int:pk>/",
        views.asignar_nota,
        name="asignar_nota",
    ),
    path(
        "reabrir/<int:pk>/",
        views.reabrir_inscripcion,
        name="reabrir_inscripcion",
    ),
]
