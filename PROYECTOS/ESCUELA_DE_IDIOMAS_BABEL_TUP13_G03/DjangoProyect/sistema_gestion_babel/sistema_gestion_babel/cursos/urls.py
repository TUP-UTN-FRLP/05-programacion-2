from django.urls import path
from . import views

urlpatterns = [
    path('', views.lista_cursos, name='lista_cursos'),
    path('crear/', views.CursoCreateView.as_view(), name='crear_curso'),
    path('editar/<int:pk>/', views.editar_curso, name='editar_curso'),
    path('eliminar/<int:pk>/', views.eliminar_curso, name='eliminar_curso'),

    path('eliminar_profesor/<int:pk>/',
         views.eliminar_profesor, name='eliminar_profesor'),

    path('crear_profesor/', views.ProfesorCreateView.as_view(),
         name='crear_profesor'),

    path('editar_profesor/<int:pk>/', views.editar_profesor,
         name='editar_profesor'),

    path('asignar-profesor/<int:curso_pk>/',
         views.asignar_profesor, name='asignar_profesor'),

    path('quitar-profesor/<int:curso_pk>/',
         views.quitar_profesor, name='quitar_profesor'),

]
