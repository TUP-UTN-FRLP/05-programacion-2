from django.urls import path

from . import views

app_name = 'canchas'

urlpatterns = [
    path('', views.canchas_publicas, name='list'),
    path('gestion/', views.CanchaListView.as_view(), name='gestion'),
    path('nueva/', views.CanchaCreateView.as_view(), name='create'),
    path('<int:pk>/', views.CanchaDetailView.as_view(), name='detail'),
    path('<int:pk>/editar/', views.CanchaUpdateView.as_view(), name='update'),
    path('<int:pk>/estado/', views.cancha_toggle_estado, name='toggle_estado'),
    path('<int:pk>/eliminar/', views.cancha_delete, name='delete'),
    path('deportes/', views.deporte_lista, name='deporte_lista'),
    path('deportes/nuevo/', views.deporte_crear, name='deporte_crear'),
    path('deportes/<int:pk>/', views.deporte_detalle, name='deporte_detalle'),
    path('deportes/<int:pk>/editar/', views.deporte_editar, name='deporte_editar'),
    path('deportes/<int:pk>/borrar/', views.deporte_borrar, name='deporte_borrar'),
]
