"""Rutas URL de la aplicación peticiones."""

from django.urls import path
from . import views

app_name = 'peticiones'

urlpatterns = [
    path('dashboard/', views.dashboard_administrativo, name='dashboard_admin'),
    path('resolver/<int:peticion_id>/', views.procesar_peticion, name='procesar_peticion'),
]
