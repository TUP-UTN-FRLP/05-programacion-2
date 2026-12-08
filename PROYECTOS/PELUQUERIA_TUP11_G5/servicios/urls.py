from django.urls import path

from . import views

app_name = 'servicios'

urlpatterns = [
    # Servicios
    path('', views.ServicioListView.as_view(), name='lista'),
    path('nuevo/', views.ServicioCreateView.as_view(), name='crear'),
    path('<int:pk>/', views.ServicioDetailView.as_view(), name='detalle'),
    path('<int:pk>/editar/', views.ServicioUpdateView.as_view(), name='editar'),
    path('<int:pk>/eliminar/', views.ServicioDeleteView.as_view(), name='eliminar'),
    # Estilistas
    path('estilistas/', views.EstilistaListView.as_view(), name='estilistas'),
    path('estilistas/nuevo/', views.EstilistaCreateView.as_view(), name='estilista_crear'),
    path('estilistas/<int:pk>/', views.EstilistaDetailView.as_view(), name='estilista_detalle'),
    path('estilistas/<int:pk>/editar/', views.EstilistaUpdateView.as_view(), name='estilista_editar'),
    path('estilistas/<int:pk>/eliminar/', views.EstilistaDeleteView.as_view(), name='estilista_eliminar'),
]
