from django.contrib import admin
from django.urls import include, path

from . import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", views.inicio, name="inicio"),
    path("proveedores/", include("proveedores.urls")),
    path("medicamentos/", include("medicamentos.urls")),
    path("movimientos/", include("movimientos.urls")),
]
