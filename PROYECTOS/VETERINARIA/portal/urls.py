from django.urls import path
from . import views

app_name = 'portal'

urlpatterns = [
    path('mascotas/<int:pk>/historia-clinica/', views.historia_clinica, name='historia_clinica'),
]
