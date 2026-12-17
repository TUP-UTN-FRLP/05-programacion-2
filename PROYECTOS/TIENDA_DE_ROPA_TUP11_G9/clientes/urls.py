from django.urls import path

from . import views

app_name = "clientes"

urlpatterns = [
    path("", views.listar_clientes, name="listar"),
    path("nuevo/", views.crear_cliente, name="crear"),
    path("<int:pk>/", views.detalle_cliente, name="detalle"),
    path("<int:pk>/editar/", views.editar_cliente, name="editar"),
    path("<int:pk>/borrar/", views.borrar_cliente, name="borrar"),
]