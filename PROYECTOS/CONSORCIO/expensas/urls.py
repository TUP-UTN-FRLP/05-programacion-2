from django.urls import path

from . import views

app_name = 'expensas'

urlpatterns = [
    path('', views.ExpensaListView.as_view(), name='lista'),
    path('nueva/', views.ExpensaCreateView.as_view(), name='crear'),
    path('generar/', views.GenerarExpensasView.as_view(), name='generar'),
    path('<int:pk>/', views.ExpensaDetailView.as_view(), name='detalle'),
    path('<int:pk>/editar/', views.ExpensaUpdateView.as_view(), name='editar'),
    path('<int:pk>/eliminar/', views.ExpensaDeleteView.as_view(), name='eliminar'),
    path('<int:pk>/pagar/', views.RegistrarPagoView.as_view(), name='pagar'),
    path('<int:pk>/pdf/', views.ExpensaPdfView.as_view(), name='pdf'),
    path('gastos/', views.GastoListView.as_view(), name='gastos'),
    path('gastos/nuevo/', views.GastoCreateView.as_view(), name='gasto_crear'),
    path('gastos/<int:pk>/editar/', views.GastoUpdateView.as_view(), name='gasto_editar'),
    path('gastos/<int:pk>/eliminar/', views.GastoDeleteView.as_view(), name='gasto_eliminar'),
]