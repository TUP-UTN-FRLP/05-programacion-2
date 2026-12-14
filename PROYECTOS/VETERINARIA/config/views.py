from django.views.generic import TemplateView
from duenios.models import Duenio
from mascotas.models import Mascota


class HomeView(TemplateView):
    template_name = 'home.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.user.is_authenticated:
            context['total_duenios'] = Duenio.objects.filter(activo=True).count()
            context['total_mascotas'] = Mascota.objects.filter(activa=True).count()
        return context      