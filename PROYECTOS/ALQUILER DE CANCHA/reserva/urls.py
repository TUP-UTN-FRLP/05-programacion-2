from django.urls import path

from .views import (
    MisReservasListView,
    ReservaCancelarView,
    ReservaClienteCreateView,
    ReservaCompletarView,
    ReservaConfirmarView,
    ReservaCreateView,
    ReservaDeleteView,
    ReservaDetailView,
    ReservaListView,
    ReservaUpdateView,
)

app_name = "reserva"

urlpatterns = [
    path("", ReservaListView.as_view(), name="reserva_list"),
    path("nueva/", ReservaCreateView.as_view(), name="reserva_create"),
    path("mias/", MisReservasListView.as_view(), name="mis_reservas"),
    path("mias/nueva/", ReservaClienteCreateView.as_view(), name="reserva_create_cliente"),
    path("<int:pk>/", ReservaDetailView.as_view(), name="reserva_detail"),
    path("<int:pk>/editar/", ReservaUpdateView.as_view(), name="reserva_update"),
    path("<int:pk>/eliminar/", ReservaDeleteView.as_view(), name="reserva_delete"),
    path("<int:pk>/confirmar/", ReservaConfirmarView.as_view(), name="reserva_confirmar"),
    path("<int:pk>/cancelar/", ReservaCancelarView.as_view(), name="reserva_cancelar"),
    path("<int:pk>/completar/", ReservaCompletarView.as_view(), name="reserva_completar"),
]
