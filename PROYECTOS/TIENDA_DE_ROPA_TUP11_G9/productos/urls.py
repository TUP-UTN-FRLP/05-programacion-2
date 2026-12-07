from django.urls import path
from . import views

app_name = "productos"

urlpatterns = [
    path("", views.listar_productos, name="listar"),
    path("<int:pk>", views.detalle_producto, name="detalle"),
    path("nuevo/", views.crear_producto, name="crear"),
    path("<int:pk>/editar/", views.editar_producto, name="editar"),
    path("<int:pk>/borrar/", views.borrar_producto, name="borrar"),
]

