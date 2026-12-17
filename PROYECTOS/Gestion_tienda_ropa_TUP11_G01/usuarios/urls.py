from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

# config/urls.py incluye este archivo con el prefijo vacío "", así que estas
# rutas quedan en la raíz del sitio.
urlpatterns = [
    # --- Dashboard ---------------------------------------------------------
    # Página principal "/" (vista propia: usuarios/views.py).
    path("", views.dashboard, name="dashboard"),

    # --- Autenticación -----------------------------------------------------
    # Usamos las vistas de autenticación que ya trae Django: validan usuario y
    # contraseña, crean o cierran la sesión y redirigen según settings
    # (LOGIN_REDIRECT_URL y LOGOUT_REDIRECT_URL).
    #
    # LoginView ya viene marcada como pública (@login_not_required),
    # por eso LoginRequiredMiddleware no la bloquea.
    # redirect_authenticated_user: si ya hay sesión, no muestra el formulario
    # otra vez y lleva directo a la página de inicio.
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="usuarios/login.html",
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    # LogoutView solo acepta POST (con token CSRF): un simple enlace o una
    # imagen de otra página no pueden cerrar la sesión del usuario.
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
]
