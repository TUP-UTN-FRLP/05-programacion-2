from django.urls import path
from . import views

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
]
    
    
    