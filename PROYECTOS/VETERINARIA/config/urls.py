"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView
from .views import HomeView

# Textos del panel de administración (los colores están en static/css/admin.css).
admin.site.site_header = 'Administración de PatitasVet'
admin.site.site_title = 'PatitasVet'
admin.site.index_title = 'Panel de administración'
# Al admin entran solo los superusuarios (por defecto Django deja pasar a cualquier staff).
admin.site.has_permission = lambda request: request.user.is_active and request.user.is_superuser

urlpatterns = [
    path('', HomeView.as_view(), name='home'),
    path('admin/', admin.site.urls),
    path('', include('portal.urls')),
    path('duenios/', include('duenios.urls')), 
    path('mascotas/', include('mascotas.urls')),
    path('accesos/', include('accesos.urls')),
    path('turnos/', include('turnos.urls')),
    path('consultas/', include('consultas.urls')),
    path('veterinarios/', include('veterinarios.urls')),

]
