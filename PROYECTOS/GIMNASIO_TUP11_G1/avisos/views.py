from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from gimnasio.paginacion import paginar
from gimnasio.permisos import staff_requerido
from .forms import AvisoForm
from .models import Aviso, Notificacion
from .servicios import enviar_aviso


@staff_requerido
def lista(request):
    avisos = Aviso.objects.annotate(
        enviados=Count('notificaciones'),
        leidos=Count('notificaciones', filter=Q(notificaciones__leida=True)),
    ).order_by('-fecha', '-pk')
    return render(request, 'avisos/lista.html', {
        'avisos': paginar(request, avisos)
    })


@staff_requerido
def crear(request):
    form = AvisoForm(
        request.POST or None, initial={'clase': request.GET.get('clase')}
    )
    if request.method == 'POST' and form.is_valid():
        enviar_aviso(form.save(commit=False), form.socios)
        messages.success(
            request, f'Aviso enviado a {form.socios.count()} socio(s).'
        )
        return redirect('avisos:lista')
    return render(request, 'crud/formulario.html', {
        'titulo': 'Nuevo aviso',
        'form': form,
        'boton': 'Enviar',
        'cancelar_url': reverse('avisos:lista'),
    })


@require_POST
@login_required
def marcar_leidas(request):
    '''La llama la campanita cuando el socio la abre.'''
    Notificacion.objects.filter(
        socio__usuario=request.user, leida=False
    ).update(leida=True)
    return HttpResponse(status=204)
