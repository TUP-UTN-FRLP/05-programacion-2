from django.contrib import admin
from django.urls import path, include
from . import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.inicio, name='home_inicio'),
    path('cursos/', include('cursos.urls')),
    path('alumnos/', include('alumnos.urls')),
    path('inscripciones/', include('inscripciones.urls')),
]
