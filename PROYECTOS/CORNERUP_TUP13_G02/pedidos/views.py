from sqlite3 import SQLITE_BUSY, SQLITE_LOCKED

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import OperationalError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from mesas.models import Mesa
from platos.models import OpcionPlato, Plato
from platos.servicios import menu_disponible

from . import borrador, servicios
from .forms import LineaPedidoForm
from .models import Pedido


def lista(request):
    estado_elegido = request.GET.get('estado', '')
    if estado_elegido not in Pedido.Estado.values:
        estado_elegido = ''

    pedidos = Pedido.objects.select_related('mesa', 'plato').order_by('creado')
    if estado_elegido:
        pedidos = pedidos.filter(estado=estado_elegido)
    else:
        pedidos = pedidos.exclude(estado=Pedido.Estado.ENTREGADO)

    en_curso = Pedido.objects.exclude(estado=Pedido.Estado.ENTREGADO).only('estado', 'mesa_id', 'ocupada_desde')
    visitas_por_estado = {}
    for pedido in en_curso:
        visitas_por_estado.setdefault(pedido.estado, set()).add(pedido.clave_visita)
    return render(request, 'pedidos/lista.html', {
        'pedidos': pedidos,
        'tarjetas': servicios.comandas_por_mesa(pedidos),
        'estados': [
            (valor, etiqueta, len(visitas_por_estado.get(valor, ())))
            for valor, etiqueta in Pedido.Estado.choices
        ],
        'en_curso': len({pedido.clave_visita for pedido in en_curso}),
        'estado_elegido': estado_elegido,
    })


def detalle(request, pk):
    pedido = get_object_or_404(Pedido, pk=pk)
    return render(request, 'pedidos/detalle.html', {'pedido': pedido})


@require_http_methods(['GET', 'POST'])
def crear(request):
    mesa_id = request.GET.get('mesa', '')
    mesa = None
    if mesa_id.isascii() and mesa_id.isdecimal() and len(mesa_id) <= 19:
        mesa = Mesa.objects.filter(pk=mesa_id).first()
    try:
        servicios.validar_mesa(mesa)
        if request.method == 'POST':
            pedido = borrador.recuperar(request.POST.get('borrador', ''), mesa)
        else:
            pedido = borrador.abrir(mesa)
    except ValidationError as error:
        return render(request, 'pedidos/carta.html', {'mesa': mesa, 'error_mesa': error.messages[0]})

    contexto = {'mesa': mesa}
    if request.method == 'POST':
        if request.POST.get('accion') == 'confirmar':
            contexto['revisando'] = True
            try:
                enviado = servicios.confirmar_borrador(mesa, pedido)
            except ValidationError as error:
                contexto['error'] = error.messages[0]
            except OperationalError as error:
                codigo_sqlite = getattr(error.__cause__, 'sqlite_errorcode', 0)
                if (codigo_sqlite & 0xff) not in (SQLITE_BUSY, SQLITE_LOCKED):
                    raise
                contexto['error'] = 'Otra operación está usando la base. Volvé a confirmar el pedido.'
            else:
                if enviado:
                    messages.success(request, f'Pedido de la {mesa} enviado a cocina.')
                else:
                    messages.info(request, f'El pedido de la {mesa} ya se envió a cocina.')
                return redirect('mesas:plano')
        else:
            _procesar_carta(request.POST, pedido, contexto)

    resumen = borrador.resumir(pedido['lineas'])
    contexto['resumen'] = resumen
    pedido.pop('revision', None)
    if resumen and all(not detalle.errores for detalle in resumen):
        contexto['total'] = sum(detalle.subtotal for detalle in resumen)
        if contexto.get('revisando'):
            pedido['revision'] = borrador.revisar(resumen)
    contexto['token'] = borrador.firmar(pedido)
    if not contexto.get('form') and not contexto.get('revisando'):
        menu, contexto['no_disponibles'] = _menu_del_mozo()
        contexto['categorias'] = [
            (categoria, [
                {
                    'plato': plato,
                    'habitual': borrador.datos_habituales(plato.variantes_carta),
                    'disponible': plato.activo,
                }
                for plato in platos
            ])
            for categoria, platos in menu
        ]
    return render(request, 'pedidos/carta.html', contexto)


def _menu_del_mozo():
    """La carta con los platos pausados incluidos (en gris), si Platos ya la ofrece."""
    try:
        from platos.servicios import menu_para_mozo, platos_no_disponibles
    except ImportError:
        return menu_disponible(), []
    return menu_para_mozo(), platos_no_disponibles()


def _procesar_carta(datos, pedido, contexto):
    accion, _, valor = datos.get('accion', '').partition(':')
    if accion == 'carta':
        return
    if accion == 'revisar':
        contexto['revisando'] = bool(pedido['lineas'])
        if not contexto['revisando']:
            contexto['error'] = 'Agregá al menos un plato.'
        return

    if not valor.isascii() or not valor.isdecimal() or len(valor) > 19:
        contexto['error'] = 'Elegí un plato o una línea del pedido.'
        return
    objetivo = int(valor)
    linea = None
    if accion in ('editar', 'actualizar', 'quitar'):
        if objetivo >= len(pedido['lineas']):
            contexto['error'] = 'La línea elegida ya no está en el pedido.'
            return
        if accion == 'quitar':
            pedido['lineas'].pop(objetivo)
            return
        linea = pedido['lineas'][objetivo]

    plato_id = linea['plato_id'] if linea else objetivo
    plato = Plato.objects.filter(pk=plato_id, activo=True).prefetch_related('opciones').first()
    if not plato:
        contexto['error'] = f'Ya no está disponible: {linea["nombre"]}.' if linea else 'El plato ya no está disponible.'
        return
    if accion == 'habitual':
        variantes = [opcion for opcion in plato.opciones.all() if opcion.tipo == OpcionPlato.Tipo.VARIANTE]
        datos = borrador.datos_habituales(variantes)
        if datos is None:
            accion = 'personalizar'
    elif accion not in ('personalizar', 'editar', 'agregar', 'actualizar'):
        contexto['error'] = 'La acción elegida no está disponible.'
        return

    guardar = accion in ('habitual', 'agregar', 'actualizar')
    form = LineaPedidoForm(datos if guardar else None, plato=plato, linea=linea)
    if guardar and form.is_valid():
        if linea:
            pedido['lineas'][objetivo] = form.linea()
        else:
            pedido['lineas'].append(form.linea())
        return

    contexto['form'] = form
    contexto['accion_guardar'] = f'actualizar:{objetivo}' if linea else f'agregar:{plato.pk}'


@require_http_methods(['POST'])
def avanzar_grupo(request):
    """Avanza los platos seleccionados de la misma visita y estado."""
    desde = request.POST.get('desde', '')
    ids = [valor for valor in request.POST.getlist('pedidos') if valor.isascii() and valor.isdecimal() and len(valor) <= 19]
    try:
        avanzados = servicios.avanzar_grupo(ids, desde)
    except ValidationError as error:
        messages.error(request, error.messages[0])
        return redirect('pedidos:lista')
    if avanzados:
        estado = avanzados[0].get_estado_display()
        if len(avanzados) == 1:
            messages.success(request, f'1 plato pasó a "{estado}".')
        else:
            messages.success(request, f'{len(avanzados)} platos pasaron a "{estado}".')
    else:
        messages.error(request, 'Esos platos ya habían cambiado de estado: no se volvieron a avanzar.')
    return redirect('pedidos:lista')


def avanzar(request, pk):
    pedido = get_object_or_404(Pedido, pk=pk)

    if request.method == 'POST':
        try:
            servicios.avanzar_estado(pedido, desde=request.POST.get('desde', ''))
        except ValidationError as error:
            messages.error(request, error.messages[0])
        else:
            messages.success(request, f'Pedido {pedido.pk}: pasó a "{pedido.get_estado_display()}".')

    return redirect('pedidos:lista')


def cuenta(request):
    mesa_id = request.GET.get('mesa', '')
    mesa = None
    if mesa_id.isascii() and mesa_id.isdecimal() and len(mesa_id) <= 19:
        mesa = Mesa.objects.filter(pk=mesa_id).first()
    try:
        pedidos, total, sin_entregar = servicios.cuenta_de_la_mesa(mesa)
    except ValidationError as error:
        return render(request, 'pedidos/cuenta.html', {'mesa': mesa, 'error_mesa': error.messages[0]})

    return render(request, 'pedidos/cuenta.html', {
        'mesa': mesa,
        'pedidos': pedidos,
        'total': total,
        'sin_entregar': sin_entregar,
        'sin_importe': servicios.importes_faltantes(pedidos),
    })
