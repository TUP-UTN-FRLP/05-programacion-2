from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from .forms import ContratoForm, EdificioForm, UnidadForm
from .models import Edificio, Unidad


def panel_obras(request):
    """
    Pantalla principal del panel de la constructora.
    Usa prefetch_related('unidades__comprador') para traer edificios, departamentos
    y titulares en pocas consultas SQL.
    """
    edificios = Edificio.objects.prefetch_related('unidades__comprador').all()
    return render(request, 'obras/panel_obras.html', {'edificios': edificios})


def crear_edificio(request):
    """Muestra el formulario vacío (GET) o valida y guarda un nuevo edificio (POST)."""
    form = EdificioForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        ed = form.save()
        messages.success(request, f'Edificio "{ed.nombre}" creado correctamente.')
        return redirect('obras:panel')
    return render(request, 'obras/edificio_form.html', {'form': form, 'titulo': 'Nuevo edificio'})


def editar_edificio(request, pk):
    """Carga un edificio existente por su PK y permite actualizar sus datos."""
    edificio = get_object_or_404(Edificio, pk=pk)
    form = EdificioForm(request.POST or None, instance=edificio)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'Edificio "{edificio.nombre}" actualizado.')
        return redirect('obras:panel')
    return render(request, 'obras/edificio_form.html', {
        'form': form,
        'titulo': f'Editar: {edificio.nombre}',
    })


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


def editar_unidad(request, pk):
    """Edita una unidad existente (bloquea datos financieros/estructurales si ya tiene contrato)."""
    unidad = get_object_or_404(Unidad, pk=pk)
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


def cargar_datos(request, unidad_id=None):
    """
    Pantalla operativa para adjudicar compradores y cerrar contratos (Iteración 2).
    Permite seleccionar cualquier unidad por ruta (/obras/cargar/<id>/) o por query (?unidad=<id>).
    """
    unidades = Unidad.objects.select_related('edificio', 'comprador').all()

    if unidad_id:
        unidad = get_object_or_404(Unidad.objects.select_related('edificio', 'comprador'), pk=unidad_id)
    elif request.GET.get('unidad', '').isdigit():
        unidad = unidades.filter(pk=int(request.GET['unidad'])).first()
    else:
        unidad = unidades.first()

    contrato_form = ContratoForm(instance=unidad) if unidad else None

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

    return render(request, 'obras/carga_datos.html', {
        'unidades': unidades,
        'unidad': unidad,
        'contrato_form': contrato_form,
    })
