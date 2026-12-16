from django.urls import path
from . import views

app_name = "medicamentos"

urlpatterns = [
    path("", views.listar_medicamentos, name="lista"),
    path("nuevo/", views.crear_medicamento, name="crear"),
    path("detalle/<int:pk>/", views.detalle_medicamento, name="detalle"),
    path("editar/<int:pk>/", views.editar_medicamento, name="editar"),
    path("eliminar/<int:pk>/", views.eliminar_medicamento, name="eliminar"),
]