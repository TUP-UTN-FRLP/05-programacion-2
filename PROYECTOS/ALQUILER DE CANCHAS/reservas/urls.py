from django.urls import path

from . import views

app_name = 'reservas'

urlpatterns = [
    path('disponibilidad/', views.disponibilidad, name='disponibilidad'),
    path('agenda/', views.agenda, name='agenda'),
    path('nueva/', views.crear_reserva, name='crear'),
    path('mis-reservas/', views.mis_reservas, name='mias'),
    path('pendientes/', views.pendientes_confirmacion, name='pendientes'),
    path('<int:pk>/cancelar/', views.cancelar_reserva, name='cancelar'),
    path('<int:pk>/confirmar/', views.confirmar_reserva, name='confirmar'),
    path('administracion/', views.todas_reservas, name='todas'),
]
