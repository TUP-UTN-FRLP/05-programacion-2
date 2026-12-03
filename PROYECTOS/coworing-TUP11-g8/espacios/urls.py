"""Rutas URL de la aplicación espacios."""

from django.urls import path
from . import views

app_name = 'espacios'

urlpatterns = [
    path('', views.catalogo_espacios, name='catalogo'),
    path('disponibilidad/', views.disponibilidad, name='disponibilidad'),
    path('gestion/', views.gestion_espacios, name='gestion'),
    path('gestion/nuevo/', views.crear_espacio, name='crear'),
    path('gestion/<int:espacio_id>/editar/', views.editar_espacio, name='editar'),
    path(
        'gestion/<int:espacio_id>/disponibilidad/',
        views.alternar_disponibilidad,
        name='alternar_disponibilidad',
    ),
    path('gestion/<int:espacio_id>/eliminar/', views.eliminar_espacio, name='eliminar'),
]
