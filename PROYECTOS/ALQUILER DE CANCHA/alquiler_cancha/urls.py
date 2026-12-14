from django.contrib import admin
from django.urls import include, path

from cuentas.views import DashboardView, inicio, post_login

urlpatterns = [
    path('', inicio, name='inicio'),
    path('admin/', admin.site.urls),
    path('cuentas/', include('django.contrib.auth.urls')),
    path('post-login/', post_login, name='post_login'),
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path('registro/', include('cuentas.urls')),
    path('clientes/', include('cliente.urls')),
    path("canchas/", include("cancha.urls")),
    path("reservas/", include("reserva.urls")),
    path("geografia/", include("geografia.urls")),
]
