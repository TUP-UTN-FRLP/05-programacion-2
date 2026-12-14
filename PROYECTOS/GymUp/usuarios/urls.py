from django.urls import path
from . import views

app_name = 'usuarios'

urlpatterns = [
    #Inicio
    path('', views.inicio, name='inicio'),

    #Rutas de Socios
    path('socios/', views.lista_socios, name='lista_socios'),
    path('socios/nuevo/', views.crear_socio, name='crear_socio'),
    path('socios/<int:pk>/', views.detalle_socio, name='detalle_socio'),
    path('socios/<int:pk>/editar/', views.editar_socio, name='editar_socio'),
    path('socios/<int:pk>/estado/', views.cambiar_estado_socio, name='cambiar_estado_socio'),

    #Rutas de Cuotas
    path('cuotas/', views.lista_cuotas, name='lista_cuotas'),
    path('cuotas/nueva/', views.crear_cuota, name='crear_cuota'),
    path('cuotas/<int:pk>/editar/', views.editar_cuota, name='editar_cuota'),
    path('cuotas/<int:pk>/pagar/', views.registrar_pago_cuota, name='registrar_pago_cuota'),
    path('cuotas/<int:pk>/eliminar/', views.eliminar_cuota, name='eliminar_cuota'),
]