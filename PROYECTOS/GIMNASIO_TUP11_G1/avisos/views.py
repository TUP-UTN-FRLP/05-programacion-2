from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.http import require_POST

from gimnasio.paginacion import ordenar, paginar
from gimnasio.permisos import staff_requerido
from .forms import AvisoForm
from .models import Aviso, Notificacion
from .servicios import enviar_aviso, resumen_notificaciones


COLUMNAS = {
    'fecha': ['fecha', 'pk'],
    'tipo': ['tipo'],
    'titulo': ['titulo'],
    'leidos': ['leidos'],
}


@staff_requerido
def lista(request):
    avisos = Aviso.objects.annotate(
        enviados=Count('notificaciones'),
        leidos=Count('notificaciones', filter=Q(notificaciones__leida=True)),
    )
    return render(request, 'avisos/lista.html', {
        'avisos': paginar(
            request, ordenar(request, avisos, COLUMNAS, '-fecha')
        )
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


@login_required
def novedades(request):
    '''La consulta la campanita cada pocos segundos.'''
    resumen = resumen_notificaciones(request)
    return JsonResponse({
        'sin_leer': resumen['sin_leer'],
        'ultima': resumen['ultima_notificacion'],
        'titulo': resumen['ultimo_titulo'],
        'html': render_to_string('avisos/notificaciones.html', resumen),
    })


@require_POST
@login_required
def marcar_leidas(request):
    '''La llama la campanita cuando el socio la abre.'''
    Notificacion.objects.filter(
        socio__usuario=request.user, leida=False
    ).update(leida=True)
    return HttpResponse(status=204)


@require_POST
@login_required
def limpiar(request):
    '''Vacía la campanita del socio.'''
    Notificacion.objects.filter(
        socio__usuario=request.user
    ).update(leida=True, oculta=True)
    return HttpResponse(status=204)
