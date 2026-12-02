from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', TemplateView.as_view(template_name='inicio.html'), name='inicio'),
    path('propietarios/', include('propietarios.urls')),
    path('unidades/', include('unidades.urls')),
    path('expensas/', include('expensas.urls')),
]