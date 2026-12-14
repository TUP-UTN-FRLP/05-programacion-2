from django.urls import path

from . import views

app_name = 'veterinarios'

urlpatterns = [
    path('', views.VeterinarioListView.as_view(), name='lista'),
    path('crear/', views.VeterinarioCreateView.as_view(), name='crear'),
    path('<int:pk>/editar/', views.VeterinarioUpdateView.as_view(), name='editar'),
]
