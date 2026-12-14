from django.urls import path

from . import views

app_name = 'cliente'

urlpatterns = [
    path('', views.ClienteList.as_view(), name='lista'),
    path('nuevo/', views.ClienteCreate.as_view(), name='crear'),
    path('mi-perfil/', views.MiPerfilView.as_view(), name='mi_perfil'),
    path('<int:pk>/', views.ClienteDetail.as_view(), name='detalle'),
    path('<int:pk>/editar/', views.ClienteUpdate.as_view(), name='editar'),
    path('<int:pk>/eliminar/', views.ClienteDelete.as_view(), name='eliminar'),
]
