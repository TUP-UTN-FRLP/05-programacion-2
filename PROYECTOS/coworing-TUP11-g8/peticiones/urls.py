"""Rutas URL de la aplicación peticiones."""

from django.urls import path
from . import views

app_name = 'peticiones'

urlpatterns = [
    path('dashboard/', views.dashboard_administrativo, name='dashboard_admin'),
    path(
        'dashboard/superadministrador/',
        views.dashboard_superadministrativo,
        name='dashboard_superadmin',
    ),
    path('resolver/<int:peticion_id>/', views.procesar_peticion, name='procesar_peticion'),
    path('responder/<int:peticion_id>/', views.responder_consulta, name='responder_consulta'),
    path('cancelar/<int:peticion_id>/', views.cancelar_peticion, name='cancelar_peticion'),
    path('editar/<int:peticion_id>/', views.editar_reserva, name='editar_reserva'),
    path('reservar/', views.buscar_espacios, name='buscar_espacios'),
    path(
        'reservar/<int:espacio_id>/',
        views.solicitar_reserva,
        name='solicitar_reserva',
    ),
    path(
        'reservas/crear/',
        views.crear_reserva_administrativa,
        name='crear_reserva_administrativa',
    ),
]
