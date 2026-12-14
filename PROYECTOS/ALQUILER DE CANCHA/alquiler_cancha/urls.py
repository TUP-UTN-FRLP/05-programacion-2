from django.contrib import admin
from django.urls import include, path

from cuentas.views import inicio

urlpatterns = [
    path('', inicio, name='inicio'),
    path('admin/', admin.site.urls),
    path('cuentas/', include('django.contrib.auth.urls')),
    path('registro/', include('cuentas.urls')),
    path('clientes/', include('cliente.urls')),
    path("canchas/", include("cancha.urls")),
    path("reservas/", include("reserva.urls")),
    path("geografia/", include("geografia.urls")),
]
