from django.urls import path
from . import views

app_name = 'mascotas'

urlpatterns = [
    #Especies
    path('especies/', views.EspecieListView.as_view(), name='especie_lista'),
    path('especies/crear/', views.EspecieCreateView.as_view(), name='especie_crear'),
    path('especies/<int:pk>/editar/', views.EspecieUpdateView.as_view(), name='especie_editar'),

    # Razas
    path('razas/', views.RazaListView.as_view(), name='raza_lista'),
    path('razas/crear/', views.RazaCreateView.as_view(), name='raza_crear'),
    path('razas/<int:pk>/editar/', views.RazaUpdateView.as_view(), name='raza_editar'),
]