"""Rutas principales del proyecto PeluClick."""
from django.contrib import admin
from django.urls import include, path

from turnos.views import InicioView

admin.site.site_header = 'PeluClick - Administración'
admin.site.site_title = 'PeluClick'
admin.site.index_title = 'Gestión de la peluquería'

urlpatterns = [
    path('', InicioView.as_view(), name='inicio'),
    path('clientes/', include('clientes.urls')),
    path('servicios/', include('servicios.urls')),
    path('turnos/', include('turnos.urls')),
    path('cuentas/', include('django.contrib.auth.urls')),
    path('admin/', admin.site.urls),
]
