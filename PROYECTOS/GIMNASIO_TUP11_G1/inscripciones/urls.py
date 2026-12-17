from django.urls import path
from . import views

app_name = 'inscripciones'

urlpatterns = [
    path('', views.lista, name='lista'),
    path('nueva/', views.crear, name='crear'),
    path('<int:pk>/', views.detalle, name='detalle'),
    path('<int:pk>/baja/', views.baja, name='baja'),
    path(
        'clase/<int:clase_pk>/baja-todos/',
        views.baja_clase, name='baja_clase'),
    ]
