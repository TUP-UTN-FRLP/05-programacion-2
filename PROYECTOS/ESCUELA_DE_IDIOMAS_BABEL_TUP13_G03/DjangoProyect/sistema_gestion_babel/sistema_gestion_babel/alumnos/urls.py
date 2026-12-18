from django.urls import path
from . import views

urlpatterns = [
    path('', views.lista_alumnos, name='alumnos_inicio'),
    path('editar_alumno/<int:pk>/', views.editar_alumno,
         name='editar_alumno'),
    path('eliminar_alumno/<int:pk>/', views.eliminar_alumno,
         name='eliminar_alumno'),
    path('crear_alumno/', views.lista_alumnos, name='crear_alumno'),
]
