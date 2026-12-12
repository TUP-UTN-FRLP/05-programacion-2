from django.urls import path

from . import views

app_name = 'expensas'

urlpatterns = [
    path('', views.ExpensaListView.as_view(), name='lista'),
    path('nueva/', views.ExpensaCreateView.as_view(), name='crear'),
    path('generar/', views.GenerarExpensasView.as_view(), name='generar'),
    path('<int:pk>/', views.ExpensaDetailView.as_view(), name='detalle'),
    path('<int:pk>/pagar/', views.RegistrarPagoView.as_view(), name='pagar'),
]