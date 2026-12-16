from django.urls import path
from . import views
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.generic import FormView

app_name = 'duenios'

urlpatterns = [
    # Listado general y detalle
    path('', views.DuenioListView.as_view(), name='lista'),
    path('<int:pk>/', views.DuenioDetailView.as_view(), name='detalle'),
    # Persona Fisica
    path('crear/fisica/', views.PersonaFisicaCreateView.as_view(), name='crear_fisica'),
    path('editar/fisica/<int:pk>/', views.PersonaFisicaUpdateView.as_view(), name='editar_fisica'),
    # Persona Jurídica
    path('crear/juridica/', views.PersonaJuridicaCreateView.as_view(), name='crear_juridica'),
    path('editar/juridica/<int:pk>/', views.PersonaJuridicaUpdateView.as_view(), name='editar_juridica'),
    path('<int:pk>/mascotas/agregar/', views.MascotaDelDuenioCreateView.as_view(), name='agregar_mascota'),
    path('suspender/<int:pk>/', views.DuenioSuspenderView.as_view(), name='suspender'),
    path('reactivar/<int:pk>/', views.DuenioReactivarView.as_view(), name='reactivar'),
]
    
    
    