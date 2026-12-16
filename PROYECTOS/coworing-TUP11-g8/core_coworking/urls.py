"""
Enrutador principal de URLs para el proyecto core_coworking.

Delega las rutas a cada aplicación modular siguiendo el patrón MVT.
"""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('django-admin/', admin.site.urls),
    path('', include('base.urls', namespace='base')),
    path('usuarios/', include('usuarios.urls', namespace='usuarios')),
    path('espacios/', include('espacios.urls', namespace='espacios')),
    path('peticiones/', include('peticiones.urls', namespace='peticiones')),
]
