"""
URL configuration for gimnasio project.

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
from django.contrib.auth.views import LogoutView
from django.urls import include, path
from avisos.views import limpiar, marcar_leidas, novedades
from inscripciones import vistas_socio
from . import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.inicio, name='inicio'),
    path('ingresar/', views.Ingresar.as_view(), name='login'),
    path('salir/', LogoutView.as_view(), name='logout'),
    path('primera-vez/', views.primera_vez, name='primera_vez'),
    path('al-ingresar/', views.al_ingresar, name='al_ingresar'),
    path('clave/', views.CambiarClave.as_view(), name='cambiar_clave'),
    path('usuario/', views.cambiar_usuario, name='cambiar_usuario'),
    path('mi-cuenta/', views.mi_cuenta, name='mi_cuenta'),
    path('mi-semana/', vistas_socio.mi_semana, name='mi_semana'),
    path(
        'clases/',
        vistas_socio.clases_disponibles,
        name='clases_disponibles',
    ),
    path('clases/<int:pk>/', vistas_socio.ver_clase, name='ver_clase'),
    path(
        'clases/<int:pk>/anotarme/',
        vistas_socio.anotarme,
        name='anotarme',
    ),
    path(
        'clases/<int:pk>/cancelar/',
        vistas_socio.cancelar,
        name='cancelar',
    ),
    path('avisos/leidas/', marcar_leidas, name='marcar_leidas'),
    path('avisos/novedades/', novedades, name='novedades'),
    path('avisos/limpiar/', limpiar, name='limpiar_notificaciones'),
    path('gestion/', views.gestion, name='gestion'),
    path('gestion/diseno/', views.diseno, name='diseno'),
    path('gestion/socios/', include('socios.urls')),
    path('gestion/clases/', include('clases.urls')),
    path('gestion/inscripciones/', include('inscripciones.urls')),
    path('gestion/avisos/', include('avisos.urls')),
]
