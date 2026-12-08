from django.urls import path

from . import views

app_name = 'avisos'

urlpatterns = [
    path('', views.lista, name='lista'),
    path('nuevo/', views.crear, name='crear'),
]
