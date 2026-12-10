from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from .forms import AvanceUnidadForm, ContratoForm, EdificioForm, PagoForm, UnidadForm
from .models import Edificio, Unidad


@login_required
def panel_obras(request):
    """
    Pantalla principal del panel de la constructora.
    Permite filtrar entre edificios activos, archivados o todos, y filtrar por edificio, piso o unidad.
    """
    filtro = request.GET.get('estado', 'activos')
    edificio_id = request.GET.get('edificio', '').strip()
    piso_param = request.GET.get('piso', '').strip()
    unidad_id = request.GET.get('unidad', '').strip()

    if filtro == 'activos':
        edificios_estado = Edificio.objects.exclude(estado=Edificio.ESTADO_ARCHIVADO)
        unidades_base = Unidad.objects.select_related('edificio', 'comprador').exclude(
            edificio__estado=Edificio.ESTADO_ARCHIVADO
        )
    elif filtro == 'archivados':
        edificios_estado = Edificio.objects.filter(estado=Edificio.ESTADO_ARCHIVADO)
        unidades_base = Unidad.objects.select_related('edificio', 'comprador').filter(
            edificio__estado=Edificio.ESTADO_ARCHIVADO
        )
    else:
        edificios_estado = Edificio.objects.all()
        unidades_base = Unidad.objects.select_related('edificio', 'comprador')

    edificios_opciones = edificios_estado
    unidades_por_edificio = (
        unidades_base.filter(edificio_id=int(edificio_id))
        if edificio_id.isdigit()
        else unidades_base
    )
    pisos_opciones = unidades_por_edificio.values_list('piso', flat=True).distinct().order_by('piso')

    piso_int = int(piso_param) if piso_param.isdigit() else None
    unidades_opciones = (
        unidades_por_edificio.filter(piso=piso_int)
        if piso_int is not None
        else unidades_por_edificio
    )
    unidad_seleccionada = (
        unidades_opciones.filter(pk=int(unidad_id)).first()
        if unidad_id.isdigit()
        else None
    )

    unidades_prefetch_qs = Unidad.objects.select_related('comprador').prefetch_related('pagos')
    if piso_int is not None:
        unidades_prefetch_qs = unidades_prefetch_qs.filter(piso=piso_int)

    edificios = edificios_estado.prefetch_related(Prefetch('unidades', queryset=unidades_prefetch_qs))
    if unidad_seleccionada:
        edificios = edificios.filter(pk=unidad_seleccionada.edificio_id)
    else:
        if edificio_id.isdigit():
            edificios = edificios.filter(pk=int(edificio_id))
        if piso_int is not None:
            edificios = edificios.filter(unidades__piso=piso_int).distinct()

    return render(request, 'obras/panel_obras.html', {
        'edificios': edificios,
        'edificios_opciones': edificios_opciones,
        'edificio_id': edificio_id,
        'pisos_opciones': pisos_opciones,
        'piso_param': piso_param,
        'unidades_opciones': unidades_opciones,
        'unidad_seleccionada': unidad_seleccionada,
        'filtro': filtro,
    })


@login_required
def crear_edificio(request):
    """Muestra el formulario vacío (GET) o valida y guarda un nuevo edificio (POST)."""
    form = EdificioForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        ed = form.save()
        messages.success(request, f'Edificio "{ed.nombre}" creado correctamente.')
        return redirect('obras:panel')
    return render(request, 'obras/edificio_form.html', {'form': form, 'titulo': 'Nuevo edificio'})


@login_required
def editar_edificio(request, pk):
    """Carga un edificio existente por su PK y permite actualizar sus datos si no está archivado."""
    edificio = get_object_or_404(Edificio, pk=pk)
    if edificio.es_archivado:
        messages.error(request, f'El edificio "{edificio.nombre}" está archivado en modo solo lectura.')
        return redirect('obras:panel')

    form = EdificioForm(request.POST or None, instance=edificio)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'Edificio "{edificio.nombre}" actualizado.')
        return redirect('obras:panel')
    return render(request, 'obras/edificio_form.html', {
        'form': form,
        'titulo': f'Editar: {edificio.nombre}',
    })


@login_required
def archivar_edificio(request, pk):
    """Pasa un edificio Finalizado a estado Archivado (solo lectura)."""
    edificio = get_object_or_404(Edificio, pk=pk)
    if request.method == 'POST':
        try:
            edificio.archivar()
            messages.success(request, f'Edificio "{edificio.nombre}" archivado en modo solo lectura.')
        except ValidationError as err:
            messages.error(request, err.messages[0])
    return redirect('obras:panel')


@login_required
def restaurar_edificio(request, pk):
    """Restaura un edificio Archivado al estado Finalizado."""
    edificio = get_object_or_404(Edificio, pk=pk)
    if request.method == 'POST':
        try:
            edificio.restaurar()
            messages.success(request, f'Edificio "{edificio.nombre}" restaurado a Finalizado.')
        except ValidationError as err:
            messages.error(request, err.messages[0])
    return redirect('obras:panel')


@login_required
def crear_unidad(request):
    """
    Da de alta una nueva unidad funcional.
    - Si viene ?edificio=<id> en la URL, preselecciona ese edificio en el formulario.
    - Pasa request.FILES al ModelForm para recibir la imagen del plano.
    """
    initial = {}
    ed_param = request.GET.get('edificio')
    if ed_param and ed_param.isdigit():
        initial['edificio'] = int(ed_param)

    form = UnidadForm(request.POST or None, request.FILES or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        unidad = form.save()
        messages.success(request, f'Unidad "{unidad.identificador}" agregada a {unidad.edificio.nombre}.')
        return redirect('obras:panel')
    return render(request, 'obras/unidad_form.html', {'form': form, 'titulo': 'Nueva unidad funcional'})


@login_required
def editar_unidad(request, pk):
    """Edita una unidad existente si su edificio no está archivado."""
    unidad = get_object_or_404(Unidad, pk=pk)
    if unidad.edificio.es_archivado:
        messages.error(request, f'El edificio "{unidad.edificio.nombre}" está archivado en modo solo lectura.')
        return redirect('obras:panel')

    form = UnidadForm(request.POST or None, request.FILES or None, instance=unidad)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'Unidad "{unidad.identificador}" actualizada.')
        return redirect('obras:panel')
    return render(request, 'obras/unidad_form.html', {
        'form': form,
        'unidad': unidad,
        'titulo': f'Editar: {unidad.identificador}',
    })


@login_required
def cargar_datos(request, unidad_id=None):
    """
    Pantalla operativa para cerrar contratos, certificar avances de obra y registrar pagos.
    Permite filtrar por edificio y seleccionar una unidad activa (excluye edificios archivados).
    """
    edificios = Edificio.objects.exclude(estado=Edificio.ESTADO_ARCHIVADO)
    edificio_id = request.GET.get('edificio', '').strip()
    piso_param = request.GET.get('piso', '').strip()
    unidades_base = Unidad.objects.select_related('edificio', 'comprador').exclude(
        edificio__estado=Edificio.ESTADO_ARCHIVADO
    )
    unidades = unidades_base.filter(edificio_id=int(edificio_id)) if edificio_id.isdigit() else unidades_base
    pisos_opciones = unidades.values_list('piso', flat=True).distinct().order_by('piso')
    if piso_param.isdigit():
        unidades = unidades.filter(piso=int(piso_param))

    if unidad_id:
        unidad = get_object_or_404(Unidad.objects.select_related('edificio', 'comprador'), pk=unidad_id)
        if unidad.edificio.es_archivado:
            messages.error(request, f'El edificio "{unidad.edificio.nombre}" está archivado en modo solo lectura.')
            return redirect('obras:panel')
    elif request.GET.get('unidad', '').isdigit():
        unidad = unidades.filter(pk=int(request.GET['unidad'])).first()
    else:
        unidad = None

    contrato_form = ContratoForm(instance=unidad) if unidad else None
    avance_form = AvanceUnidadForm(instance=unidad) if unidad else None
    pago_form = PagoForm() if unidad else None

    if request.method == 'POST' and unidad:
        accion = request.POST.get('accion')
        if accion == 'cerrar_contrato':
            contrato_form = ContratoForm(request.POST, instance=unidad)
            if contrato_form.is_valid():
                contrato_form.save()
                messages.success(
                    request,
                    f'Contrato cerrado: "{unidad.identificador}" adjudicada a {unidad.comprador.nombre}.',
                )
                return redirect('obras:cargar_unidad', unidad_id=unidad.id)
        elif accion == 'certificar_avance':
            avance_form = AvanceUnidadForm(request.POST, instance=unidad)
            if avance_form.is_valid():
                unidad_guardada = avance_form.save(commit=False)
                unidad_guardada.ultimo_certificado = avance_form.cleaned_data['fecha_certificado']
                unidad_guardada.save()
                unidad_guardada.edificio.actualizar_estado_automatico()
                messages.success(
                    request,
                    f'Avance de "{unidad_guardada.identificador}" certificado ({unidad_guardada.avance_obra}%).',
                )
                return redirect('obras:cargar_unidad', unidad_id=unidad_guardada.id)
        elif accion == 'registrar_pago':
            pago_form = PagoForm(request.POST, request.FILES)
            if not unidad.tiene_contrato:
                messages.error(request, 'Primero debés adjudicar un comprador a la unidad.')
            elif not unidad.cuotas_totales or unidad.cuotas_pagadas >= unidad.cuotas_totales:
                messages.warning(request, 'El plan de cuotas ya está 100% cancelado.')
            elif pago_form.is_valid():
                pago = pago_form.save(commit=False)
                pago.unidad = unidad
                pago.numero_cuota = unidad.cuotas_pagadas + 1
                pago.monto_usd = Decimal(str(unidad.valor_cuota_usd))
                pago.full_clean()
                pago.save()
                messages.success(request, f'Cuota #{pago.numero_cuota} registrada con comprobante.')
                return redirect('obras:cargar_unidad', unidad_id=unidad.id)

    return render(request, 'obras/carga_datos.html', {
        'edificios': edificios,
        'edificio_id': edificio_id,
        'pisos_opciones': pisos_opciones,
        'piso_param': piso_param,
        'unidades': unidades,
        'unidad': unidad,
        'contrato_form': contrato_form,
        'avance_form': avance_form,
        'pago_form': pago_form,
        'pagos': unidad.pagos.all() if unidad else [],
    })