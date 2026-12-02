"""Rutas URL de la aplicación espacios."""

from django.urls import path
from . import views

app_name = 'espacios'

urlpatterns = [
    path('', views.catalogo_espacios, name='catalogo'),
]
