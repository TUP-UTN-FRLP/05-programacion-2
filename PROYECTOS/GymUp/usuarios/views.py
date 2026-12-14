from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from . import servicios
from .forms import CuotaForm, SocioForm
from .models import Cuota, Socio
# Create your views here.

def inicio(request):
    """
    Pantalla principal (dashboard) con métricas rápidas del gimnasio.
    """
    socios_activos = Socio.objects.filter(activo=True)
    cantidad_deudores = sum(1 for socio in socios_activos if socio.es_deudor)
    cuotas_pendientes = Cuota.objects.filter(pagada=False).count()

    context = {
        'total_socios': socios_activos.count(),
        'cantidad_deudores': cantidad_deudores,
        'cuotas_pendientes': cuotas_pendientes,
    }
    return render(request, 'index.html', context)


# ==========================================
# CRUD DE SOCIOS
# ==========================================

def lista_socios(request):
    """
    Lista todos los socios con soporte para búsqueda por DNI, nombre o apellido.
    """
    busqueda = request.GET.get('q', '').strip()
    socios = Socio.objects.all()

    if busqueda:
        socios = socios.filter(
            Q(dni__icontains=busqueda) |
            Q(nombre__icontains=busqueda) |
            Q(apellido__icontains=busqueda)
        )

    context = {
        'socios': socios,
        'busqueda': busqueda,
    }
    return render(request, 'usuarios/lista_socios.html', context)


def detalle_socio(request, pk):
    """
    Muestra los datos de un socio específico y su historial de cuotas.
    """
    socio = get_object_or_404(Socio, pk=pk)
    cuotas = socio.cuotas.all()

    context = {
        'socio': socio,
        'cuotas': cuotas,
    }
    return render(request, 'usuarios/detalle_socio.html', context)


def crear_socio(request):
    """
    Crea un nuevo socio validando los datos mediante SocioForm.
    """
    if request.method == 'POST':
        form = SocioForm(request.POST)
        if form.is_valid():
            socio = form.save()
            messages.success(request, f"Socio {socio.apellido}, {socio.nombre} creado correctamente.")
            return redirect('usuarios:lista_socios')
    else:
        form = SocioForm()

    context = {
        'form': form,
        'titulo': 'Nuevo Socio',
    }
    return render(request, 'usuarios/form_socio.html', context)


def editar_socio(request, pk):
    """
    Edita los datos de un socio existente.
    """
    socio = get_object_or_404(Socio, pk=pk)

    if request.method == 'POST':
        form = SocioForm(request.POST, instance=socio)
        if form.is_valid():
            form.save()
            messages.success(request, f"Datos de {socio.apellido}, {socio.nombre} actualizados.")
            return redirect('usuarios:detalle_socio', pk=socio.pk)
    else:
        form = SocioForm(instance=socio)

    context = {
        'form': form,
        'titulo': f'Editar Socio: {socio.apellido}, {socio.nombre}',
        'socio': socio,
    }
    return render(request, 'usuarios/form_socio.html', context)


@require_POST
def cambiar_estado_socio(request, pk):
    """
    Realiza baja o alta lógica invirtiendo el campo 'activo' del socio.
    """
    socio = get_object_or_404(Socio, pk=pk)
    socio.activo = not socio.activo
    socio.save()

    estado_texto = "reactivado" if socio.activo else "dado de baja"
    messages.info(request, f"El socio {socio.apellido}, {socio.nombre} fue {estado_texto}.")
    return redirect('usuarios:lista_socios')


# ==========================================
# CRUD DE CUOTAS
# ==========================================

def lista_cuotas(request):
    """
    Lista todas las cuotas con filtro opcional por estado (pagadas / pendientes).
    """
    estado = request.GET.get('estado', 'todas')
    cuotas = Cuota.objects.select_related('socio').all()

    if estado == 'pagadas':
        cuotas = cuotas.filter(pagada=True)
    elif estado == 'pendientes':
        cuotas = cuotas.filter(pagada=False)

    context = {
        'cuotas': cuotas,
        'estado_actual': estado,
    }
    return render(request, 'usuarios/lista_cuotas.html', context)


def crear_cuota(request):
    """
    Genera una nueva cuota mensual. Permite preseleccionar un socio vía ?socio=<id>.
    """
    socio_id = request.GET.get('socio')
    initial = {'socio': socio_id} if socio_id else None

    if request.method == 'POST':
        form = CuotaForm(request.POST)
        if form.is_valid():
            try:
                cuota = servicios.generar_cuota(form.save(commit=False))
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, f"Cuota '{cuota.periodo}' generada para {cuota.socio}.")
                return redirect('usuarios:detalle_socio', pk=cuota.socio.pk)
    else:
        form = CuotaForm(initial=initial)

    context = {
        'form': form,
        'titulo': 'Nueva Cuota',
    }
    return render(request, 'usuarios/form_cuota.html', context)


def editar_cuota(request, pk):
    """
    Edita los datos de una cuota existente.
    """
    cuota = get_object_or_404(Cuota, pk=pk)

    if request.method == 'POST':
        form = CuotaForm(request.POST, instance=cuota)
        if form.is_valid():
            form.save()
            messages.success(request, f"Cuota '{cuota.periodo}' actualizada correctamente.")
            return redirect('usuarios:detalle_socio', pk=cuota.socio.pk)
    else:
        form = CuotaForm(instance=cuota)

    context = {
        'form': form,
        'titulo': f'Editar Cuota: {cuota.periodo}',
        'cuota': cuota,
    }
    return render(request, 'usuarios/form_cuota.html', context)


@require_POST
def registrar_pago_cuota(request, pk):
    """
    Marca una cuota pendiente como pagada usando la capa de servicios.
    """
    cuota = get_object_or_404(Cuota, pk=pk)
    try:
        servicios.registrar_pago(cuota)
        messages.success(request, f"Pago registrado para la cuota '{cuota.periodo}'.")
    except ValidationError as error:
        messages.warning(request, " ".join(error.messages))

    return redirect('usuarios:detalle_socio', pk=cuota.socio.pk)


@require_POST
def eliminar_cuota(request, pk):
    """
    Elimina una cuota de la base de datos.
    """
    cuota = get_object_or_404(Cuota, pk=pk)
    socio_pk = cuota.socio.pk
    periodo = cuota.periodo
    cuota.delete()
    messages.info(request, f"Cuota '{periodo}' eliminada.")
    return redirect('usuarios:detalle_socio', pk=socio_pk)