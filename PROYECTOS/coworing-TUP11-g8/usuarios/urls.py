"""Rutas URL de la aplicación usuarios."""

from django.urls import path
from . import views

app_name = 'usuarios'

urlpatterns = [
    path('acceso/', views.acceso_usuario, name='acceso_usuario'),
    path('registro/', views.registro_usuario, name='registro_usuario'),
    path('redireccion/', views.redireccion_post_login, name='redireccion_post_login'),
    path('panel/', views.panel_usuario, name='panel_usuario'),
    path('gestion/crear/', views.crear_usuario_jerarquico, name='crear_usuario'),
    path(
        'gestion/eliminar/<int:usuario_id>/',
        views.eliminar_usuario_jerarquico,
        name='eliminar_usuario',
    ),
    path(
        'gestion/reactivar/<int:usuario_id>/',
        views.reactivar_usuario,
        name='reactivar_usuario',
    ),
    path('salir/', views.cerrar_sesion, name='cerrar_sesion'),
]
