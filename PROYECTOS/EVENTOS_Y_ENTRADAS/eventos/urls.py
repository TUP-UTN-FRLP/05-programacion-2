from django.urls import path

from . import views

app_name = 'eventos'

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('<int:pk>/comprar/', views.comprar, name='comprar'),
    path('<int:pk>/', views.evento_publico, name='evento_publico'),
    path('entrada/<str:codigo>/', views.resumen, name='resumen'),
]
