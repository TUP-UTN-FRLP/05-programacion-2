from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

# Enrutador global del proyecto: delega cada prefijo de URL a su app correspondiente
urlpatterns = [
    path('admin/', admin.site.urls),            # Panel de administración nativo de Django
    path('accounts/login/', auth_views.LoginView.as_view(), name='login'),
    path('accounts/logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('usuarios/', include('usuarios.urls')), # Padrón de compradores (backoffice)
    path('obras/', include('obras.urls')),      # Gestión de edificios, unidades y contratos
    path('', include('portal.urls')),           # Portal público de compradores
]

# En modo desarrollo (DEBUG=True), sirve los archivos subidos por usuarios (planos y comprobantes)
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
