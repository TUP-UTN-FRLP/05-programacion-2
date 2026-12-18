from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import NoReverseMatch, reverse
from django.utils import timezone

from mesas.forms import DatosMesaForm, ElementoForm, MesaForm, UbicarForm
from mesas.models import PLANO_ALTO, PLANO_ANCHO, ElementoPlano, Mesa
from mesas.plano import estado_de, mesas_del_plano
from mesas.servicios import (
    DIRECCIONES,
    agregar_elemento,
    buscar_lugar_para,
    cambiar_forma,
    eliminar_mesa,
    girar_elemento,
    liberar_mesa,
    mover,
    proximo_numero,
    redimensionar_elemento,
    ubicar_clientes,
)


def lista(request):
    # «Mesas» abre directo el salón: el plano ya muestra todas las mesas y su estado.
    return redirect('mesas:plano')


def detalle(request, pk):
    mesa = get_object_or_404(Mesa, pk=pk)
    return render(request, 'mesas/detalle.html', {
        'mesa': mesa,
        'url_tomar_pedido': _url_tomar_pedido(mesa) if mesa.estado == 'ocupada' else None,
        'url_ver_cuenta': _url_ver_cuenta(mesa) if mesa.estado == 'ocupada' else None,
    })


def crear(request):
    if request.method == 'POST':
        form = MesaForm(request.POST)
        if form.is_valid():
            mesa = form.save()
            messages.success(request, f'{mesa} creada.')
            if not mesa.en_plano:
                messages.warning(
                    request,
                    f'El plano está lleno: la {mesa} quedó sin lugar. '
                    'Hacé espacio y ubicala desde Armar salón.',
                )
            return redirect('mesas:detalle', pk=mesa.pk)
    else:
        form = MesaForm()
    return render(request, 'mesas/formulario.html', {
        'form': form,
        'encabezado': 'Nueva mesa',
    })


def editar(request, pk):
    mesa = get_object_or_404(Mesa, pk=pk)
    encabezado = f'Editar {mesa}'
    if request.method == 'POST':
        form = MesaForm(request.POST, instance=mesa)
        if form.is_valid():
            mesa = form.save()
            messages.success(request, f'{mesa} actualizada.')
            return redirect('mesas:detalle', pk=mesa.pk)
    else:
        form = MesaForm(instance=mesa)
    return render(request, 'mesas/formulario.html', {
        'form': form,
        'encabezado': encabezado,
        'mesa': mesa,
    })


def eliminar(request, pk):
    mesa = get_object_or_404(Mesa, pk=pk)
    # Si se llegó desde Armar salón, al terminar se vuelve al armado.
    desde_armar = request.GET.get('desde') == 'armar'
    if request.method == 'POST':
        try:
            eliminar_mesa(mesa)
        except ValidationError as error:
            if desde_armar:
                _avisar(request, error.messages[0], 'error')
                return _volver_al_armado(mesa=mesa)
            messages.error(request, error.messages[0])
            return redirect('mesas:detalle', pk=pk)
        if desde_armar:
            _avisar(request, f'{mesa} quitada del plano.')
            return _volver_al_armado()
        messages.success(request, f'{mesa} eliminada.')
        return redirect('mesas:plano')
    return render(request, 'mesas/confirmar_baja.html', {'mesa': mesa, 'desde_armar': desde_armar})

# --- Plano del salón ---------------------------------------------------------

def _url_tomar_pedido(mesa):
    """Link a la pantalla de Pedidos para esta mesa, si Pedidos ya la tiene."""
    try:
        return reverse('pedidos:crear') + f'?mesa={mesa.pk}'
    except NoReverseMatch:
        return None


def _url_ver_cuenta(mesa):
    """Link a la cuenta de la mesa (app Pedidos), si Pedidos ya la tiene."""
    try:
        return reverse('pedidos:cuenta') + f'?mesa={mesa.pk}'
    except NoReverseMatch:
        return None


def _avisar(request, texto, tipo='ok'):
    """Guarda un aviso para mostrarlo dentro del panel del salón.

    Los mensajes comunes se ven arriba de todo, pero la pantalla del salón vuelve
    directo al plano, así que el aviso se muestra al lado del plano.
    """
    request.session['aviso_plano'] = {'texto': texto, 'tipo': tipo}


def _ir_al_plano(nombre_url, mesa=None, elemento=None, mover_hacia=None):
    """Redirige al salón y deja la pantalla en el plano (no arriba de todo).

    El ancla le dice al navegador hasta dónde bajar:
    - #salon: el plano (en el servicio).
    - #controles: la barra de flechas, fija arriba del plano (en el armado).
    - #mover-abajo (por ejemplo): la flecha que se usó. Está en la misma barra, así
      que la pantalla queda quieta en el mismo lugar; además el navegador la deja
      marcada y con Enter se repite el movimiento.
    """
    url = reverse(nombre_url)
    if mesa is not None:
        url += f'?mesa={mesa.pk}'
    elif elemento is not None:
        url += f'?elemento={elemento.pk}'
    if mover_hacia:
        return redirect(f'{url}#mover-{mover_hacia}')
    if nombre_url == 'mesas:armar':
        return redirect(f'{url}#controles')
    return redirect(f'{url}#salon')


def _volver_al_armado(mesa=None, elemento=None, mover_hacia=None):
    return _ir_al_plano('mesas:armar', mesa=mesa, elemento=elemento, mover_hacia=mover_hacia)


def _contexto_plano(request, modo, mesa_elegida=None):
    mesas = Mesa.objects.all()
    elementos = ElementoPlano.objects.all()
    elemento_elegido = None
    if mesa_elegida is None and request.GET.get('mesa', '').isdigit():
        mesa_elegida = mesas.filter(pk=request.GET['mesa']).first()
    elif mesa_elegida is None and request.GET.get('elemento', '').isdigit():
        elemento_elegido = elementos.filter(pk=request.GET['elemento']).first()
    aviso = request.session.pop('aviso_plano', None)
    # En el armado, las flechas están en una barra fija arriba del plano.
    elegido = mesa_elegida if mesa_elegida and mesa_elegida.en_plano else elemento_elegido
    controles = None
    if modo == 'armar' and elegido is not None:
        if mesa_elegida:
            accion = reverse('mesas:armar_mesa', args=[mesa_elegida.pk])
        else:
            accion = reverse('mesas:armar_elemento', args=[elemento_elegido.pk])
        controles = {'accion': accion, 'nombre': str(elegido)}
    return {
        'modo': modo,
        'controles': controles,
        'mesas_plano': mesas_del_plano(mesas, mesa_elegida),
        'mesas_sin_lugar': [m for m in mesas if not m.en_plano],
        'elementos': elementos,
        'mesa_elegida': mesa_elegida,
        'estado_elegida': estado_de(mesa_elegida) if mesa_elegida else None,
        'elemento_elegido': elemento_elegido,
        'cantidad_libres': sum(1 for m in mesas if estado_de(m) == 'libre'),
        'cantidad_ocupadas': sum(1 for m in mesas if estado_de(m) == 'ocupada'),
        'cantidad_cerradas': sum(1 for m in mesas if estado_de(m) == 'cerrada'),
        'plano_ancho': PLANO_ANCHO,
        'plano_alto': PLANO_ALTO,
        'aviso': aviso,
        'url_pantalla': reverse('mesas:armar' if modo == 'armar' else 'mesas:plano'),
        # Hasta dónde baja la página al tocar algo del plano (siempre el mismo lugar).
        'ancla': 'controles' if modo == 'armar' else 'salon',
    }


def plano(request):
    contexto = _contexto_plano(request, 'servicio')
    mesa = contexto['mesa_elegida']
    if mesa and contexto['estado_elegida'] == 'libre':
        contexto['form'] = UbicarForm()
    if mesa and contexto['estado_elegida'] == 'ocupada':
        contexto['url_tomar_pedido'] = _url_tomar_pedido(mesa)
        contexto['url_ver_cuenta'] = _url_ver_cuenta(mesa)
        contexto['tiempo_ocupada'] = _tiempo_desde(mesa.ocupada_desde)
        contexto['apertura'] = _apertura(mesa.ocupada_desde)
        contexto['resumen_pedido'] = _resumen_pedido(mesa)
    return render(request, 'mesas/plano.html', contexto)


def _apertura(momento):
    """«16:39» si se sentaron hoy; «16/12 23:50» si fue otro día."""
    if momento is None:
        return None
    local = timezone.localtime(momento)
    if local.date() == timezone.localdate():
        return local.strftime('%H:%M')
    return local.strftime('%d/%m %H:%M')


def _tiempo_desde(momento):
    """«24 min» o «1 h 05 min»: cuánto hace que se sentaron."""
    if momento is None:
        return None
    minutos = max(0, int((timezone.now() - momento).total_seconds() // 60))
    if minutos < 60:
        return f'{minutos} min'
    return f'{minutos // 60} h {minutos % 60:02d} min'


def _resumen_pedido(mesa):
    """Lo que pidió la mesa en esta visita, para el resumen del costado.

    Usa la cuenta de la app Pedidos. Si Pedidos no está, el salón se ve igual,
    sin el resumen (mismo criterio que _url_tomar_pedido con NoReverseMatch).
    """
    try:
        from pedidos.servicios import cuenta_de_la_mesa
    except ImportError:
        return None
    try:
        pedidos, total, _sin_entregar = cuenta_de_la_mesa(mesa)
    except ValidationError:
        return None
    return {
        'lineas': [
            {'cantidad': p.cantidad, 'nombre': p.plato.nombre, 'subtotal': p.subtotal}
            for p in pedidos
        ],
        'total': total,
        'faltan_importes': any(p.subtotal is None for p in pedidos),
    }


def ubicar(request, pk):
    mesa = get_object_or_404(Mesa, pk=pk)
    if request.method != 'POST':
        return _ir_al_plano('mesas:plano', mesa=mesa)
    form = UbicarForm(request.POST)
    if form.is_valid():
        try:
            ubicar_clientes(mesa, form.cleaned_data['personas'], form.cleaned_data['sillas_extra'])
        except ValidationError as error:
            _avisar(request, error.messages[0], 'error')
        else:
            # Sentar a los clientes y tomar el pedido son dos momentos distintos:
            # se vuelve al plano con la mesa elegida, y "Tomar pedido" queda a mano
            # para cuando el grupo esté listo.
            _avisar(request, f'Clientes ubicados en la {mesa}.')
    else:
        _avisar(request, next(iter(form.errors.values()))[0], 'error')
    return _ir_al_plano('mesas:plano', mesa=mesa)


def liberar(request, pk):
    mesa = get_object_or_404(Mesa, pk=pk)
    if request.method == 'POST':
        liberar_mesa(mesa)
        _avisar(request, f'La {mesa} quedó libre.')
    return _ir_al_plano('mesas:plano', mesa=mesa)


def _pantalla_de_armado(request, mesa_elegida=None, form_datos=None):
    contexto = _contexto_plano(request, 'armar', mesa_elegida)
    contexto['form_elemento'] = ElementoForm()
    contexto['formas'] = Mesa.FORMAS
    mesa = contexto['mesa_elegida']
    if mesa and form_datos is None:
        form_datos = DatosMesaForm(instance=mesa)
    contexto['form_datos'] = form_datos
    return render(request, 'mesas/plano.html', contexto)


def armar(request):
    return _pantalla_de_armado(request)


def armar_mesa(request, pk):
    mesa = get_object_or_404(Mesa, pk=pk)
    if request.method != 'POST':
        return _volver_al_armado(mesa=mesa)
    accion = request.POST.get('accion', '')
    try:
        if accion == 'buscar-lugar':
            buscar_lugar_para(mesa)
            _avisar(request, f'La {mesa} ya tiene lugar en el plano.')
        elif accion.startswith('forma-'):
            cambiar_forma(mesa, accion.removeprefix('forma-'))
            _avisar(request, f'La {mesa} ahora es {mesa.get_forma_display().lower()}.')
        else:
            mover(mesa, accion)
            return _volver_al_armado(mesa=mesa, mover_hacia=accion)
    except ValidationError as error:
        _avisar(request, error.messages[0], 'error')
        if accion in DIRECCIONES:
            return _volver_al_armado(mesa=mesa, mover_hacia=accion)
    return _volver_al_armado(mesa=mesa)


def armar_datos(request, pk):
    """Número, sillas y estado de una mesa, sin salir de Armar salón."""
    mesa = get_object_or_404(Mesa, pk=pk)
    if request.method != 'POST':
        return _volver_al_armado(mesa=mesa)
    form = DatosMesaForm(request.POST, instance=mesa)
    if form.is_valid():
        mesa = form.save()
        _avisar(request, f'{mesa} guardada. Seguís en el armado.')
        return _volver_al_armado(mesa=mesa)
    # Con errores se muestra la misma pantalla, con el formulario y sus mensajes.
    return _pantalla_de_armado(request, Mesa.objects.get(pk=pk), form)


def nueva_mesa_en_plano(request):
    """Agrega una mesa con el próximo número, directo en el primer lugar libre."""
    if request.method != 'POST':
        return _volver_al_armado()
    forma = request.POST.get('forma', '')
    if forma not in Mesa.MEDIDAS:
        _avisar(request, 'Elegí la forma de la mesa.', 'error')
        return _volver_al_armado()
    mesa = Mesa(numero=proximo_numero(), capacidad=Mesa.SILLAS_INICIALES[forma], forma=forma)
    if mesa.lugar_libre() is None:
        _avisar(request, 'No hay lugar libre en el plano. Mové o quitá algo para hacer espacio.', 'error')
        return _volver_al_armado()
    mesa.save()
    _avisar(request, f'{mesa} agregada en el primer lugar libre. Movela, cambiale los datos o elegí otra.')
    return _volver_al_armado(mesa=mesa)


def armar_elemento(request, pk):
    elemento = get_object_or_404(ElementoPlano, pk=pk)
    if request.method != 'POST':
        return _volver_al_armado(elemento=elemento)
    accion = request.POST.get('accion', '')
    try:
        if accion == 'quitar':
            elemento.delete()
            _avisar(request, f'{elemento} quitado del plano.')
            return _volver_al_armado()
        if accion == 'agrandar':
            redimensionar_elemento(elemento, 40)
        elif accion == 'achicar':
            redimensionar_elemento(elemento, -40)
        elif accion == 'girar':
            girar_elemento(elemento)
        else:
            mover(elemento, accion)
            return _volver_al_armado(elemento=elemento, mover_hacia=accion)
    except ValidationError as error:
        _avisar(request, error.messages[0], 'error')
        if accion in DIRECCIONES:
            return _volver_al_armado(elemento=elemento, mover_hacia=accion)
    return _volver_al_armado(elemento=elemento)


def nuevo_elemento(request):
    if request.method == 'POST':
        form = ElementoForm(request.POST)
        if form.is_valid():
            elemento = agregar_elemento(form.cleaned_data['tipo'])
            _avisar(request, f'{elemento} agregado. Movelo con las flechas.')
            return _volver_al_armado(elemento=elemento)
        _avisar(request, 'Elegí qué querés agregar.', 'error')
    return _volver_al_armado()
