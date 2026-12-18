
from django.urls import path
from . import views

app_name = "proveedores"

urlpatterns = [
    path("", views.lista_proveedores, name="lista"),
    path("nuevo/", views.crear_proveedor, name="crear"),
    path("<int:pk>/", views.detalle_proveedor, name="detalle"),
    path("<int:pk>/editar/", views.editar_proveedor, name="editar"),
    path("<int:pk>/dar-de-baja/", views.dar_de_baja_proveedor, name="dar_de_baja"),
]
