from django.urls import path

from . import views

app_name = 'portal'

urlpatterns = [
    path('', views.MiCuentaView.as_view(), name='mi_cuenta'),
    path('expensas/', views.MisExpensasView.as_view(), name='mis_expensas'),
    path('contrasena/', views.CambiarContrasenaView.as_view(), name='cambiar_contrasena'),
    path('expensas/<int:pk>/', views.MiExpensaView.as_view(), name='mi_expensa'),
    path('expensas/<int:pk>/pdf/', views.MiExpensaPdfView.as_view(), name='mi_expensa_pdf'),
    path('expensas/<int:pk>/cupon/', views.GenerarCuponView.as_view(), name='generar_cupon'),
    path('cupones/<int:pk>/', views.CuponView.as_view(), name='cupon'),
    path('cupones/<int:pk>/pagar/', views.PagarCuponView.as_view(), name='pagar_cupon'),
    path('unidades/<int:pk>/invitacion/', views.GenerarInvitacionView.as_view(), name='generar_invitacion'),
    path('inquilinos/<int:pk>/baja/', views.BajaInquilinoView.as_view(), name='baja_inquilino'),
]
