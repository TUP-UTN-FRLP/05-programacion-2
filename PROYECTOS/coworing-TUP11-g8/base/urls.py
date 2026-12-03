"""Rutas URL de la aplicación base."""

from django.urls import path
from . import views

app_name = 'base'

urlpatterns = [
    path('', views.landing_page, name='landing'),
    path('editar-bienvenida/', views.editar_bienvenida, name='editar_bienvenida'),
]
