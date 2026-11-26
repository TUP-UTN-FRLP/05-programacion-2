from django.urls import path

from . import views

app_name = 'canchas'

urlpatterns = [
    path('deportes/', views.deporte_lista, name='deporte_lista'),
    path('deportes/nuevo/', views.deporte_crear, name='deporte_crear'),
    path('deportes/<int:pk>/', views.deporte_detalle, name='deporte_detalle'),
    path('deportes/<int:pk>/editar/', views.deporte_editar, name='deporte_editar'),
    path('deportes/<int:pk>/borrar/', views.deporte_borrar, name='deporte_borrar'),
]