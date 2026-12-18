"""Rutas URL del módulo platos para CornerUp!."""

from django.urls import path
from . import views

app_name = 'platos'

urlpatterns = [
    path('', views.lista, name='lista'),
    path('nuevo/', views.crear, name='crear'),
    path('<int:plato_id>/', views.detalle, name='detalle'),
    path('editar/<int:plato_id>/', views.editar, name='editar'),
    path('eliminar/<int:plato_id>/', views.eliminar, name='eliminar'),
    path('cambiar-estado/<int:plato_id>/', views.toggle_activo, name='toggle_activo'),
]