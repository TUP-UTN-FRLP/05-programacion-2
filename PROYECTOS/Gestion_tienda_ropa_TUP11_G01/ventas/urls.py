from django.urls import path

from . import views

urlpatterns = [
    path('', views.historial_ventas, name='historial_ventas'),
    path('nueva/', views.crear_venta, name='crear_venta'),
    path('<int:pk>/', views.detalle_venta, name='detalle_venta'),
]
