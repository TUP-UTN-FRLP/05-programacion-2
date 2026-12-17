from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.urls import include, path

from inquilinos.views import RegistroInquilinoView

from .views import IngresoView, InicioView

# Marca del admin (un solo lugar). site_url: el link "Ver sitio" vuelve al panel.
admin.site.site_header = 'Consorcio Sur · Administración'
admin.site.site_title = 'Consorcio Sur'
admin.site.index_title = 'Panel de administración'
admin.site.site_url = '/'

urlpatterns = [
    path('admin/', admin.site.urls),
    path('login/', IngresoView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('registro/', RegistroInquilinoView.as_view(), name='registro'),
    path('', InicioView.as_view(), name='inicio'),
    path('propietarios/', include('propietarios.urls')),
    path('unidades/', include('unidades.urls')),
    path('expensas/', include('expensas.urls')),
    path('mi-cuenta/', include('portal.urls')),
]
