from django.contrib import admin
from django.urls import include, path

from . import views

urlpatterns = [
    path("", views.inicio, name="banco_inicio"),
    path("admin/", admin.site.urls),
    path("cuentas/", include("cuentas.urls")),
    path("titulares/", include("titulares.urls")),
    path("geografica/", include("geografica.urls")),
]
