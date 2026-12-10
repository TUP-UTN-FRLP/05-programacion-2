from django.urls import path
from . import views

# Namespace de la app: permite referenciar rutas en templates como {% url 'obras:panel' %}
app_name = 'obras'

urlpatterns = [
    # Listado general de edificios y sus unidades
    path('', views.panel_obras, name='panel'),
    # Alta, edición, archivado y restauración de edificios
    path('edificios/nuevo/', views.crear_edificio, name='crear_edificio'),
    path('edificios/<int:pk>/editar/', views.editar_edificio, name='editar_edificio'),
    path('edificios/<int:pk>/archivar/', views.archivar_edificio, name='archivar_edificio'),
    path('edificios/<int:pk>/restaurar/', views.restaurar_edificio, name='restaurar_edificio'),
    # Alta y edición de unidades funcionales
    path('unidades/nueva/', views.crear_unidad, name='crear_unidad'),
    path('unidades/<int:pk>/editar/', views.editar_unidad, name='editar_unidad'),
    # Pantalla operativa de contratos y certificación de avances
    path('cargar/', views.cargar_datos, name='cargar'),
    path('cargar/<int:unidad_id>/', views.cargar_datos, name='cargar_unidad'),
]