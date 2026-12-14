from django.urls import path
from . import views

app_name = 'socios'

urlpatterns = [
    path('', views.lista_socios, name='lista'),
    path('nuevo/', views.crear_socio, name='crear'),
    path('<int:pk>/editar/', views.editar_socio, name='editar'),
    path('<int:pk>/baja/', views.baja_socio, name='baja'),
    path('<int:pk>/alta/', views.alta_socio, name='alta'),
]
