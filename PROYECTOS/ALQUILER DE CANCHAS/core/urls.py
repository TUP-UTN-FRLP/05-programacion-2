from django.urls import path

from . import views

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('conocenos/', views.conocenos, name='conocenos'),
    path('ingresar/', views.ingresar, name='ingresar'),
    path('cerrar-sesion/', views.cerrar_sesion, name='cerrar_sesion'),
]
