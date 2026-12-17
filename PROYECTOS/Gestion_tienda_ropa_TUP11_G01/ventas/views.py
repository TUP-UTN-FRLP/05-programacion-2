from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from productos.models import VarianteProducto

from .forms import DetalleVentaFormSet, VentaForm
from .models import DetalleVenta, Venta


def crear_venta(request):
    if request.method == 'POST':
        form = VentaForm(request.POST)
        formset = DetalleVentaFormSet(request.POST, prefix='detalles')
        if form.is_valid() and formset.is_valid():
            lineas = [f.cleaned_data for f in formset if f.cleaned_data]
            if not lineas:
                form.add_error(None, 'Agregá al menos una variante a la venta.')
            else:
                cantidades = defaultdict(int)
                for linea in lineas:
                    cantidades[linea['variante'].pk] += linea['cantidad']
                with transaction.atomic():
                    variantes = {
                        v.pk: v for v in VarianteProducto.objects.select_for_update()
                        .select_related('producto').filter(pk__in=cantidades)
                    }
                    sin_stock = []
                    for pk, cantidad in cantidades.items():
                        variante = variantes.get(pk)
                        if variante is None:
                            sin_stock.append(f'La variante {pk} ya no está disponible')
                        elif variante.stock < cantidad:
                            sin_stock.append(
                                f'{variante} (disponible: {variante.stock}, solicitado: {cantidad})'
                            )
                    if sin_stock:
                        form.add_error(None, 'Stock insuficiente: ' + '; '.join(sin_stock) + '.')
                    else:
                        venta = form.save(commit=False)
                        venta.usuario = request.user if request.user.is_authenticated else None
                        venta.total = sum(
                            (variantes[l['variante'].pk].producto.precio_venta * l['cantidad'] for l in lineas),
                            Decimal('0.00'),
                        )
                        venta.save()
                        for linea in lineas:
                            variante = variantes[linea['variante'].pk]
                            cantidad = linea['cantidad']
                            DetalleVenta.objects.create(
                                venta=venta, variante=variante, cantidad=cantidad,
                                precio_unitario=variante.producto.precio_venta,
                                subtotal=variante.producto.precio_venta * cantidad,
                            )
                        for pk, cantidad in cantidades.items():
                            variante = variantes[pk]
                            variante.stock -= cantidad
                            variante.save(update_fields=['stock'])
                        messages.success(request, f'Venta #{venta.pk} registrada correctamente.')
                        return redirect('detalle_venta', pk=venta.pk)
    else:
        form = VentaForm()
        formset = DetalleVentaFormSet(prefix='detalles')
    return render(request, 'ventas/crear_venta.html', {'form': form, 'formset': formset})


def historial_ventas(request):
    ventas = Venta.objects.select_related('usuario').prefetch_related('detalles__variante__producto')
    fecha_desde = request.GET.get('desde', '').strip()
    fecha_hasta = request.GET.get('hasta', '').strip()
    medio_pago = request.GET.get('medio_pago', '').strip()
    try:
        if fecha_desde:
            dia = datetime.strptime(fecha_desde, '%Y-%m-%d').date()
            inicio = timezone.make_aware(datetime.combine(dia, time.min))
            ventas = ventas.filter(fecha__gte=inicio)
        if fecha_hasta:
            dia = datetime.strptime(fecha_hasta, '%Y-%m-%d').date() + timedelta(days=1)
            fin = timezone.make_aware(datetime.combine(dia, time.min))
            ventas = ventas.filter(fecha__lt=fin)
    except ValueError:
        messages.error(request, 'Ingresá las fechas con un formato válido.')
    if medio_pago in Venta.MedioPago.values:
        ventas = ventas.filter(medio_pago=medio_pago)
    return render(request, 'ventas/historial_ventas.html', {
        'ventas': ventas, 'fecha_desde': fecha_desde, 'fecha_hasta': fecha_hasta,
        'medio_pago_seleccionado': medio_pago, 'medios_pago': Venta.MedioPago.choices,
    })


def detalle_venta(request, pk):
    venta = get_object_or_404(
        Venta.objects.select_related('usuario').prefetch_related('detalles__variante__producto'), pk=pk
    )
    return render(request, 'ventas/detalle_venta.html', {'venta': venta})
