"""Vistas basadas en funciones del módulo platos para CornerUp!."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from .forms import PlatoForm
from .models import Plato
from .servicios import eliminar_plato as servicio_eliminar_plato


def lista(request):
    """Lista los platos del menú con filtros opcionales por categoría y búsqueda."""
    platos = Plato.objects.all().order_by('categoria', 'nombre')
    categorias = Plato._meta.get_field('categoria').choices
    categorias_validas = dict(categorias)

    categoria = request.GET.get('categoria', '').strip()
    busqueda = request.GET.get('q', '').strip()

    if categoria in categorias_validas:
        platos = platos.filter(categoria=categoria)
    else:
        categoria = ''

    if busqueda:
        platos = platos.filter(nombre__icontains=busqueda)

    hay_platos = Plato.objects.exists()
    hay_filtros = bool(categoria or busqueda)

    return render(request, 'platos/lista_platos.html', {
        'platos': platos,
        'categorias': categorias,
        'categoria_seleccionada': categoria,
        'busqueda': busqueda,
        'hay_platos': hay_platos,
        'hay_filtros': hay_filtros,
    })


def detalle(request, plato_id):
    """Muestra la ficha de detalle de un plato puntual."""
    plato = get_object_or_404(Plato, id=plato_id)
    return render(request, 'platos/detalle_plato.html', {
        'plato': plato,
    })


def crear(request):
    """Crea un nuevo plato validando los datos mediante PlatoForm."""
    if request.method == 'POST':
        form = PlatoForm(request.POST)
        if form.is_valid():
            plato = form.save()
            messages.success(request, 'Plato creado correctamente.')
            return redirect('platos:detalle', plato_id=plato.id)
    else:
        form = PlatoForm()

    return render(request, 'platos/form_plato.html', {
        'form': form,
        'plato': None,
        'es_edicion': False,
    })


def editar(request, plato_id):
    """Edita un plato existente mediante PlatoForm."""
    plato = get_object_or_404(Plato, id=plato_id)
    if request.method == 'POST':
        form = PlatoForm(request.POST, instance=plato)
        if form.is_valid():
            plato = form.save()
            messages.success(request, 'Plato actualizado correctamente.')
            return redirect('platos:detalle', plato_id=plato.id)
    else:
        form = PlatoForm(instance=plato)

    return render(request, 'platos/form_plato.html', {
        'form': form,
        'plato': plato,
        'es_edicion': True,
    })


def eliminar(request, plato_id):
    """Muestra confirmación y elimina un plato delegando en el servicio eliminar_plato."""
    plato = get_object_or_404(Plato, id=plato_id)
    if request.method == 'POST':
        nombre_plato = plato.nombre
        try:
            servicio_eliminar_plato(plato)
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
            return redirect('platos:detalle', plato_id=plato.id)

        messages.success(request, f'El plato "{nombre_plato}" fue eliminado correctamente.')
        return redirect('platos:lista')

    return render(request, 'platos/eliminar_plato.html', {
        'plato': plato,
    })


def toggle_activo(request, plato_id):
    """Alterna la disponibilidad (activo) de un plato sin eliminarlo."""
    if request.method == 'POST':
        plato = get_object_or_404(Plato, id=plato_id)
        activo = not plato.activo
        candidatos = Plato.objects.filter(pk=plato.pk, activo=plato.activo)
        if activo:
            candidatos = candidatos.filter(precio__isnull=False)
        if not candidatos.update(activo=activo):
            messages.error(request, f'Revisá el precio y la disponibilidad de "{plato.nombre}" antes de activar el plato.')
            return _volver(request)
        estado = 'activado' if activo else 'desactivado'
        messages.info(request, f'El plato "{plato.nombre}" fue {estado}.')
        return _volver(request)
    return redirect('platos:lista')


def _volver(request):
    """Vuelve a la dirección de "siguiente" si es de este sitio; si no, a la lista."""
    siguiente = request.POST.get('siguiente', '')
    if url_has_allowed_host_and_scheme(
        siguiente,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(siguiente)
    return redirect('platos:lista')
