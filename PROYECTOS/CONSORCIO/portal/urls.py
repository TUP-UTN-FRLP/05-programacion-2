from django.urls import path

from . import views

app_name = 'portal'

urlpatterns = [
    path('', views.MiCuentaView.as_view(), name='mi_cuenta'),
    path('expensas/', views.MisExpensasView.as_view(), name='mis_expensas'),
    path('expensas/<int:pk>/', views.MiExpensaView.as_view(), name='mi_expensa'),
    path('unidades/<int:pk>/invitacion/', views.GenerarInvitacionView.as_view(), name='generar_invitacion'),
    path('inquilinos/<int:pk>/baja/', views.BajaInquilinoView.as_view(), name='baja_inquilino'),
]
