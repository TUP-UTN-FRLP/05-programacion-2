from django.urls import path

from . import views

app_name = "usuarios"

urlpatterns = [
    path("", views.listado, name="listado"),
    path("nuevo/", views.alta, name="alta"),
    path("<int:pk>/", views.detalle, name="detalle"),
    path("<int:pk>/editar/", views.editar, name="editar"),
    path("<int:pk>/eliminar/", views.baja, name="baja"),
    # Roles / áreas
    path("roles/", views.roles, name="roles"),
    path("roles/nuevo/", views.rol_alta, name="rol_alta"),
    path("roles/<int:pk>/", views.rol_detalle, name="rol_detalle"),
    path("roles/<int:pk>/editar/", views.rol_editar, name="rol_editar"),
    path("roles/<int:pk>/eliminar/", views.rol_baja, name="rol_baja"),
]
