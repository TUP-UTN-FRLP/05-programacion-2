from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from obras.models import Edificio
from .forms import CompradorForm
from .models import Comprador


@login_required
def lista_compradores(request):
    """
    Muestra el padrón de compradores con búsqueda y filtros desde el servidor:
    - q: busca coincidencia parcial en nombre, DNI o email.
    - edificio: filtra clientes con unidades en un edificio específico.
    - estado: 'con_unidades' o 'sin_unidades'.
    """
    compradores = Comprador.objects.prefetch_related('unidades__edificio').all()

    q = request.GET.get('q', '').strip()
    edificio_id = request.GET.get('edificio', '').strip()
    estado = request.GET.get('estado', '').strip()

    if q:
        compradores = compradores.filter(
            Q(nombre__icontains=q) | Q(dni__icontains=q) | Q(email__icontains=q)
        )
    if edificio_id.isdigit():
        compradores = compradores.filter(unidades__edificio_id=int(edificio_id)).distinct()
    if estado == 'con_unidades':
        compradores = compradores.filter(unidades__isnull=False).distinct()
    elif estado == 'sin_unidades':
        compradores = compradores.filter(unidades__isnull=True)

    return render(request, 'usuarios/compradores.html', {
        'compradores': compradores,
        'edificios': Edificio.objects.all(),
        'q': q,
        'edificio_id': edificio_id,
        'estado': estado,
    })


@login_required
def crear_comprador(request):
    """Registra un nuevo comprador en el padrón."""
    form = CompradorForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        comprador = form.save()
        messages.success(request, f'Comprador "{comprador.nombre}" registrado correctamente.')
        return redirect('usuarios:lista')
    return render(request, 'usuarios/comprador_form.html', {
        'form': form,
        'titulo': 'Registrar nuevo comprador',
    })


@login_required
def editar_comprador(request, pk):
    """Actualiza los datos de un comprador existente (bloquea nombre y DNI si tiene unidades)."""
    comprador = get_object_or_404(Comprador, pk=pk)
    form = CompradorForm(request.POST or None, instance=comprador)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'Datos de "{comprador.nombre}" actualizados.')
        return redirect('usuarios:lista')
    return render(request, 'usuarios/comprador_form.html', {
        'form': form,
        'comprador': comprador,
        'titulo': f'Editar comprador: {comprador.nombre}',
    })


@login_required
def eliminar_comprador(request, pk):
    """Elimina un comprador únicamente por POST y si no posee unidades adjudicadas."""
    comprador = get_object_or_404(Comprador, pk=pk)
    if request.method == 'POST':
        if not comprador.puede_eliminarse():
            messages.error(request, 'No se puede eliminar un comprador con unidades adjudicadas.')
        else:
            nombre = comprador.nombre
            comprador.delete()
            messages.success(request, f'Comprador "{nombre}" eliminado del padrón.')
    return redirect('usuarios:lista')
