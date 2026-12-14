from datetime import datetime, timedelta
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, Exists, F, OuterRef
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from clases.models import Actividad, Clase, DiaSemana, DURACION_MINUTOS
from gimnasio.paginacion import paginar
from gimnasio.permisos import socio_requerido
from .models import Inscripcion
from .servicios import inscribir_socio


POR_PAGINA = 5


def proxima_clase(dias, ahora):
    '''Busca la próxima clase de la semana, empezando por hoy.'''
    hoy = ahora.isoweekday()
    for faltan in range(8):
        numero = (hoy + faltan - 1) % 7 + 1
        for clase in dias[numero]:
            # Faltan 7: es hoy, pero de la semana que viene
            if faltan > 0 or clase.horario > ahora.time():
                cuando = {0: 'Hoy', 1: 'Mañana'}.get(
                    faltan, f'El {DiaSemana(numero).label.lower()}'
                )
                return {'clase': clase, 'cuando': cuando}
    return None


@socio_requerido
def mi_semana(request):
    ahora = timezone.localtime()
    mis_clases = Clase.objects.filter(
        inscripciones__socio=request.socio
    ).prefetch_related('dias').order_by('horario', 'actividad')
    dias = {numero: [] for numero in DiaSemana.values}
    sin_dias = []
    for clase in mis_clases:
        numeros = [dia.numero for dia in clase.dias.all()]
        for numero in numeros:
            dias[numero].append(clase)
        if not numeros:
            sin_dias.append(clase)
    return render(request, 'inscripciones/mi_semana.html', {
        'semana': [
            (numero, nombre, dias[numero])
            for numero, nombre in DiaSemana.choices
        ],
        'hoy': ahora.isoweekday(),
        'proxima': proxima_clase(dias, ahora),
        'sin_dias': sin_dias,
    })


@socio_requerido
def clases_disponibles(request):
    hoy = timezone.localdate().isoweekday()
    dia = request.GET.get('dia', '')
    dia = int(dia) if dia in map(str, DiaSemana.values) else hoy
    actividad = request.GET.get('actividad', '')
    clases = Clase.objects.all()
    if actividad:
        clases = clases.filter(actividad=actividad)
    cantidades = dict(
        clases.filter(dias__isnull=False).order_by()
        .values_list('dias__numero').annotate(Count('pk'))
    )
    del_dia = clases.filter(dias__numero=dia).annotate(
        libres=F('cupo_maximo') - Count('inscripciones', distinct=True),
        es_mia=Exists(Inscripcion.objects.filter(
            socio=request.socio, clase=OuterRef('pk')
        )),
    ).prefetch_related('dias').order_by('horario', 'actividad', 'pk')
    return render(request, 'inscripciones/clases_disponibles.html', {
        'clases': paginar(request, del_dia, POR_PAGINA),
        'actividades': Actividad.choices,
        'dias': [
            (numero, nombre, cantidades.get(numero, 0))
            for numero, nombre in DiaSemana.choices
        ],
        'actividad_sel': actividad,
        'dia_sel': dia,
        'hoy': hoy,
    })


@require_POST
@socio_requerido
def anotarme(request, pk):
    clase = get_object_or_404(Clase, pk=pk)
    try:
        inscribir_socio(request.socio, clase)
    except ValidationError as error:
        for mensaje in error.messages:
            messages.error(request, mensaje)
    else:
        messages.success(request, f'Te inscribiste a {clase.actividad}.')
    # Vuelve al mismo día y actividad que estaba mirando
    return redirect(
        f'{reverse("clases_disponibles")}?{request.GET.urlencode()}'
    )


@socio_requerido
def cancelar(request, pk):
    inscripcion = get_object_or_404(
        Inscripcion, socio=request.socio, clase_id=pk
    )
    clase = inscripcion.clase
    if request.method == 'POST':
        inscripcion.delete()
        messages.success(request, f'Cancelaste {clase.actividad}.')
        return redirect('mi_semana')
    return render(request, 'crud/confirmar_eliminacion.html', {
        'titulo': f'Cancelar {clase.actividad}',
        'objeto': f'{clase.get_dias_display()} a las {clase.horario:%H:%M}',
        'advertencia': 'Dejás tu lugar todas las semanas. Si la clase se '
                       'llena, no vas a poder volver a inscribirte.',
        'boton': 'Cancelar clase',
        'volver': 'Conservar mi lugar',
        'cancelar_url': reverse('mi_semana'),
    })


@socio_requerido
def ver_clase(request, pk):
    clase = get_object_or_404(
        Clase.objects.select_related('entrenador').prefetch_related('dias'),
        pk=pk,
    )
    inicio = datetime.combine(timezone.localdate(), clase.horario)
    return render(request, 'inscripciones/ver_clase.html', {
        'clase': clase,
        'fin': (inicio + timedelta(minutes=DURACION_MINUTOS)).time(),
        'libres': clase.cupos_disponibles(),
        'es_mia': clase.inscripciones.filter(socio=request.socio).exists(),
        'volver_url': (
            f'{reverse("clases_disponibles")}'
            f'?{request.GET.urlencode()}'
        ),
    })
