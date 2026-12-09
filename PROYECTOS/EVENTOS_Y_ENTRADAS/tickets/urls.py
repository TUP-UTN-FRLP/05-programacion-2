from django.urls import path

from . import views

app_name = 'tickets'

urlpatterns = [
    path('', views.lista, name='lista'),
    path('comprar/', views.comprar, name='comprar'),
    path('<int:pk>/', views.detalle, name='detalle'),
]
