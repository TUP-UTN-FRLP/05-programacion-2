from django.urls import path
from . import views

app_name = 'portal'

urlpatterns = [
    path('mis-mascotas/', views.mis_mascotas, name='mis_mascotas'),
    path('mascotas/<int:pk>/historia-clinica/', views.historia_clinica, name='historia_clinica'),
]
