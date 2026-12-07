from django.urls import path

from . import views

app_name = "categorias"

urlpatterns = [
    path("", views.listado, name="listado"),
    path("nuevo/", views.alta, name="alta"),
    path("<int:pk>/", views.detalle, name="detalle"),
    path("<int:pk>/editar/", views.editar, name="editar"),
    path("<int:pk>/eliminar/", views.baja, name="baja"),
]
