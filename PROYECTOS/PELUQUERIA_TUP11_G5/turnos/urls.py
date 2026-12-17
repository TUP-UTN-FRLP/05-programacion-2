from django.urls import path

from . import views

app_name = 'turnos'

urlpatterns = [
    path('', views.TurnoListView.as_view(), name='lista'),
    path('nuevo/', views.TurnoCreateView.as_view(), name='crear'),
    path('<int:pk>/', views.TurnoDetailView.as_view(), name='detalle'),
    path('<int:pk>/editar/', views.TurnoUpdateView.as_view(), name='editar'),
    path('<int:pk>/eliminar/', views.TurnoDeleteView.as_view(), name='eliminar'),
    path('<int:pk>/estado/<str:estado>/', views.CambiarEstadoView.as_view(), name='cambiar_estado'),
]
