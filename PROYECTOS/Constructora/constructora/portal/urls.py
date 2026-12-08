from django.urls import path
from . import views

# Namespace de la app pública del comprador
app_name = 'portal'

urlpatterns = [
    path('', views.inicio, name='inicio'),
]
