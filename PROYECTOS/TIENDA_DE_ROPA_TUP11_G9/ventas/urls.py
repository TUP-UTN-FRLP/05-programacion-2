from django.urls import path

from . import views

app_name = "ventas"

urlpatterns = [
    path("", views.venta_lista, name="listar"),
    path("nueva/", views.venta_crear, name="crear"),
    path("<int:pk>/", views.venta_detalle, name="detalle"),
    path("<int:pk>/editar/", views.venta_editar, name="editar"),
    path("<int:pk>/borrar/", views.venta_borrar, name="borrar"),
]
