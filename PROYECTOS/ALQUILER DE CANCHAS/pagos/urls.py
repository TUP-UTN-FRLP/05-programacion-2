from django.urls import path

from . import views

app_name = 'pagos'

urlpatterns = [
    path('caja/', views.caja, name='caja'),
    path('reserva/<int:reserva_id>/', views.pagos_reserva, name='reserva'),
    path('reserva/<int:reserva_id>/registrar/', views.registrar_pago, name='registrar'),
    path('<int:pago_id>/anular/', views.anular_pago, name='anular'),
]