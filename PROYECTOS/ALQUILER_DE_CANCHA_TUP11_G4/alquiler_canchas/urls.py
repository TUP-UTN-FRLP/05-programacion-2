"""
URL configuration for alquiler_canchas project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path(
        "admin/logout/",
        auth_views.LogoutView.as_view(next_page="/admin/login/"),
    ),
    path("admin/", admin.site.urls),
    path(
        "",
        RedirectView.as_view(pattern_name="reservas:publica", permanent=False),
    ),
    path(
        "iniciar-sesion/",
        auth_views.LoginView.as_view(
            template_name="cuentas/iniciar_sesion.html",
            redirect_authenticated_user=True,
        ),
        name="iniciar_sesion",
    ),
    path(
        "cerrar-sesion/",
        auth_views.LogoutView.as_view(),
        name="cerrar_sesion",
    ),
    path("clientes/", include("clientes.urls")),
    path("canchas/", include("canchas.urls")),
    path("reservas/", include("reservas.urls")),
]
