from django.urls import path
from . import views

app_name = "cancha"

urlpatterns = [
    path('', views.listar_canchas, name='listar_canchas'),
    path('crear/', views.crear_cancha, name='crear_cancha'),
    path("<int:pk>/", views.CanchaDetail.as_view(), name='detalle'),
    path('editar/<int:pk>/', views.editar_cancha, name='editar_cancha'),
    path('eliminar/<int:pk>/', views.eliminar_cancha, name='eliminar_cancha')
]
