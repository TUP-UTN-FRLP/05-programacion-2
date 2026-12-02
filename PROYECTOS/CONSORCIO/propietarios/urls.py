from django.urls import path

from . import views

app_name = 'propietarios'

urlpatterns = [
    path('', views.PropietarioListView.as_view(), name='lista'),
    path('nuevo/', views.PropietarioCreateView.as_view(), name='crear'),
    path('<int:pk>/', views.PropietarioDetailView.as_view(), name='detalle'),
    path('<int:pk>/editar/', views.PropietarioUpdateView.as_view(), name='editar'),
    path('<int:pk>/eliminar/', views.PropietarioDeleteView.as_view(), name='eliminar'),
]