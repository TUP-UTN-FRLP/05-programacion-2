from django.contrib.auth import views as auth_views
from django.urls import path

from . import views
from .forms import LoginDNIForm

app_name = 'accesos'

urlpatterns = [
    path(
        'login/',
        auth_views.LoginView.as_view(
            template_name='registration/login.html',
            authentication_form=LoginDNIForm,
            redirect_authenticated_user=True,
        ),
        name='login',
    ),
    # LogoutView solo acepta POST (Django 5+): el botón vive en base.html.
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('registro/', views.RegistroView.as_view(), name='registro'),
    path('cambiar-clave/', views.CambiarClaveView.as_view(), name='password_change'),
]
