from urllib.parse import urlencode

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date

from asistentes.models import Asistente
from tickets.models import Ticket
from tickets.servicios import vender_entrada

from .forms import DatosCompraForm
from .models import Evento

# Si queda menos de este porcentaje de la capacidad, se avisa en el front.
UMBRAL_POCAS_ENTRADAS = 0.10
MAX_EN_CARRUSEL = 8

# Tonos de los degradados de cada evento (azul, naranja, violeta, ámbar,
# rosa, verde azulado): se distinguen bien con cualquier tipo de daltonismo.
MATICES = [205, 35, 265, 50, 325, 180]


def preparar_evento(evento):
    """Agrega al evento los datos que necesita el template."""
    vendidas = getattr(evento, 'vendidas', None)
    if vendidas is None:  # evento que no viene del annotate de `inicio`
        vendidas = evento.tickets.count()
    evento.disponibles = max(evento.capacidad - vendidas, 0)
    evento.agotado = evento.disponibles == 0
    evento.pocas_entradas = (
        0 < evento.disponibles <= evento.capacidad * UMBRAL_POCAS_ENTRADAS
    )
    # Color propio para cada evento (no tienen imagen todavía).
    evento.matiz = MATICES[evento.pk % len(MATICES)]
    return evento


def inicio(request):
    futuros = Evento.objects.filter(fecha__gte=timezone.localdate())

    # Filtros del buscador (todos opcionales, llegan por GET).
    q = request.GET.get('q', '').strip()
    lugar = request.GET.get('lugar', '').strip()
    categoria = request.GET.get('categoria', '').strip()
    fecha = parse_date(request.GET.get('fecha', '').strip())

    if categoria not in dict(Evento.CATEGORIAS):
        categoria = ''

    proximos = futuros
    if q:
        proximos = proximos.filter(
            Q(nombre__icontains=q) | Q(descripcion__icontains=q)
        )
    if lugar:
        proximos = proximos.filter(lugar=lugar)
    if categoria:
        proximos = proximos.filter(categoria=categoria)
    if fecha:
        proximos = proximos.filter(fecha=fecha)

    proximos = proximos.annotate(vendidas=Count('tickets')).order_by('fecha', 'nombre')
    eventos = [preparar_evento(e) for e in proximos]

    # Cada chip conserva los demás filtros y cambia solo la categoría.
    base = {'q': q, 'lugar': lugar, 'fecha': fecha.isoformat() if fecha else ''}
    base = {k: v for k, v in base.items() if v}

    def url_categoria(clave):
        params = dict(base)
        if clave:
            params['categoria'] = clave
        return '?' + urlencode(params) + '#proximos' if params else '?#proximos'

    chips = [{'clave': '', 'nombre': 'Todos', 'url': url_categoria(''),
              'activo': not categoria}]
    chips += [
        {'clave': c, 'nombre': n, 'url': url_categoria(c), 'activo': c == categoria}
        for c, n in Evento.CATEGORIAS if c != 'otros'
    ]

    hay_filtros = bool(q or lugar or categoria or fecha)

    return render(request, 'eventos/inicio.html', {
        # El carrusel solo aparece sin filtros: es la portada.
        'destacados': [] if hay_filtros else eventos[:MAX_EN_CARRUSEL],
        'eventos': eventos,
        'lugares': futuros.order_by('lugar').values_list('lugar', flat=True).distinct(),
        'chips': chips,
        'filtros': {'q': q, 'lugar': lugar, 'categoria': categoria,
                    'fecha': fecha.isoformat() if fecha else ''},
        'hay_filtros': hay_filtros,
    })


def evento_publico(request, pk):
    evento = preparar_evento(get_object_or_404(Evento, pk=pk))
    return render(request, 'eventos/evento_publico.html', {'evento': evento})


def comprar(request, pk):
    evento = preparar_evento(get_object_or_404(Evento, pk=pk))
    form = DatosCompraForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        datos = form.cleaned_data
        try:
            with transaction.atomic():
                # get_or_create: si el DNI ya existe no se pisan sus datos.
                asistente, _ = Asistente.objects.get_or_create(
                    dni=datos['dni'],
                    defaults={
                        'nombre': datos['nombre'],
                        'apellido': datos['apellido'],
                        'email': datos['email'],
                    },
                )
                ticket = vender_entrada(asistente, evento)
        except ValidationError as e:
            form.add_error(None, e)
        else:
            return redirect('eventos:resumen', codigo=ticket.codigo)

    return render(request, 'eventos/comprar.html', {
        'form': form,
        'evento': evento,
    })


def resumen(request, codigo):
    ticket = get_object_or_404(
        Ticket.objects.select_related('evento', 'asistente'),
        codigo=codigo,
    )
    return render(request, 'eventos/resumen_compra.html', {'ticket': ticket})
