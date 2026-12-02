from django.urls import path

from . import views

app_name = 'unidades'

urlpatterns = [
    path('', views.UnidadListView.as_view(), name='lista'),
    path('nueva/', views.UnidadCreateView.as_view(), name='crear'),
    path('<int:pk>/', views.UnidadDetailView.as_view(), name='detalle'),
    path('<int:pk>/editar/', views.UnidadUpdateView.as_view(), name='editar'),
    path('<int:pk>/eliminar/', views.UnidadDeleteView.as_view(), name='eliminar'),
]