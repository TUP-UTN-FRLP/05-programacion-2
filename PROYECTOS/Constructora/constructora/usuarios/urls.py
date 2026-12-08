from django.urls import path
from . import views

# Namespace de la app de compradores: {% url 'usuarios:lista' %}, etc.
app_name = 'usuarios'

urlpatterns = [
    path('', views.lista_compradores, name='lista'),
    path('nuevo/', views.crear_comprador, name='crear'),
    path('<int:pk>/editar/', views.editar_comprador, name='editar'),
    path('<int:pk>/eliminar/', views.eliminar_comprador, name='eliminar'),
]
