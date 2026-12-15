"""Configuración de URLs del proyecto Mesa de ayuda."""
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from . import views
from .formularios import IngresoForm

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path(
        "ingresar/",
        auth_views.LoginView.as_view(authentication_form=IngresoForm, redirect_authenticated_user=True),
        name="login",
    ),
    path("salir/", auth_views.LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
    path("usuarios/", include("usuarios.urls")),
    path("categorias/", include("categorias.urls")),
    path("tickets/", include("tickets.urls")),
]
