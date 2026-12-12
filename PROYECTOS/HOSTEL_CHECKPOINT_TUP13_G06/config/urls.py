"""
URLs raíz de CHECKPOINT.

Cada app tiene su propio urls.py con app_name y el proyecto los incluye (cap18:244-293).
Las tres se incluyen en "" y cada una lleva su prefijo en plural adentro (D-35).
"""

from django.contrib import admin
from django.urls import include, path

# Marca del panel de administración.
admin.site.site_header = "CHECKPOINT · Administración"
admin.site.site_title = "CHECKPOINT"
admin.site.index_title = "Gestión del hostel"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),  # login, logout (cap21:105-134)
    path("", include("habitaciones.urls")),
    path("", include("huespedes.urls")),
    path("", include("reservas.urls")),
]
