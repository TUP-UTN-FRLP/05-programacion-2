from django.urls import path

from reservas import views

app_name = "reservas"

urlpatterns = [
    path("", views.reserva_lista, name="lista"),
    path("nueva/", views.reserva_crear, name="crear"),
    path("horarios/", views.configurar_horarios, name="horarios"),
    path("<int:pk>/", views.reserva_detalle, name="detalle"),
    path("<int:pk>/editar/", views.reserva_editar, name="editar"),
    path("<int:pk>/eliminar/", views.reserva_eliminar, name="eliminar"),
    path("reservar/", views.reserva_publica, name="publica"),
    path("grilla/", views.reserva_grilla, name="grilla"),
    path("api/horas-disponibles/", views.horas_disponibles_api,
         name="horas_disponibles"),
    path(
        "<int:pk>/avanzar-estado/",
        views.reserva_avanzar_estado,
        name="avanzar_estado",
    ),
]
