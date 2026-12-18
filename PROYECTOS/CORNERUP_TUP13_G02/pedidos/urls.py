from django.urls import path

from . import views

app_name = 'pedidos'

urlpatterns = [
    path('', views.lista, name='lista'),
    path('nuevo/', views.crear, name='crear'),
    path('cuenta/', views.cuenta, name='cuenta'),
    path('<int:pk>/', views.detalle, name='detalle'),
    path('<int:pk>/avanzar/', views.avanzar, name='avanzar'),
    path('avanzar-grupo/', views.avanzar_grupo, name='avanzar_grupo'),
]
