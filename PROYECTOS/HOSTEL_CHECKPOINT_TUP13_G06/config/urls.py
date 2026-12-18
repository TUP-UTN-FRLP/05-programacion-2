"""
URLs raíz de CHECKPOINT.

Cada app tiene su propio urls.py con app_name y el proyecto los incluye (cap18:244-293).
Las cuatro se incluyen en "" y cada una lleva su prefijo en plural adentro (D-35).
La portada ("") vive en reservas porque combina datos de las tres apps (D-56).
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "CHECKPOINT · Administración"
admin.site.site_title = "CHECKPOINT"
admin.site.index_title = "Gestión del hostel"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),  # login, logout (cap21:105-134)
    path("", include("habitaciones.urls")),
    path("", include("huespedes.urls")),
    path("", include("reservas.urls")),
    path("", include("oficina.urls")),
]

# [EXTERNO] (D-57): en desarrollo, Django sirve las fotos subidas desde MEDIA_ROOT.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
