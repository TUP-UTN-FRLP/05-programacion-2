from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, resolve_url
from django.urls import reverse
from django.views.generic import TemplateView

from expensas.servicios import grafico_cobranza, resumen_general

from .formularios import FormularioLogin
from .permisos import SoloStaffMixin, es_staff, es_usuario_portal


class IngresoView(LoginView):
    """
    Login con destino según el rol:
    staff -> panel de administración; propietario o inquilino -> "Mi cuenta".
    (Los usuarios sin rol ya los frena FormularioLogin.)
    """
    authentication_form = FormularioLogin
    redirect_authenticated_user = True

    def get_redirect_url(self):
        # Un propietario solo puede volver (?next=) a páginas de su portal:
        # mandarlo a /propietarios/ terminaría en un 403.
        url = super().get_redirect_url()
        if url and not es_staff(self.request.user) and not url.startswith(reverse('portal:mi_cuenta')):
            return ''
        return url

    def get_default_redirect_url(self):
        if es_staff(self.request.user):
            return resolve_url('inicio')
        return resolve_url('portal:mi_cuenta')


class InicioView(SoloStaffMixin, TemplateView):
    template_name = 'inicio.html'

    def handle_no_permission(self):
        # La raíz del sitio no le da 403 a un vecino: lo lleva a su cuenta.
        if es_usuario_portal(self.request.user):
            return redirect('portal:mi_cuenta')
        return super().handle_no_permission()

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['resumen'] = resumen_general()
        contexto['grafico'] = grafico_cobranza(contexto['resumen'])
        return contexto
