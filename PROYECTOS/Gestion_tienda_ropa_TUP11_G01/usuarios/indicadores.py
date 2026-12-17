"""Consultas de los indicadores del dashboard (etapa 8, paso 1).

Cada indicador es una función independiente que devuelve datos ya listos
(diccionarios o listas), así la vista solo tiene que juntarlos y la plantilla
mostrarlos. Ninguna función modifica la base de datos.

Fechas: las ventas se guardan en UTC (USE_TZ = True), pero "hoy" y "este mes"
se cuentan en hora argentina (TIME_ZONE = 'America/Argentina/Buenos_Aires').
Por eso se calculan los límites en hora local y se filtra con rangos
[inicio, fin): fecha >= inicio y fecha < fin.

Las funciones que dependen de la fecha reciben un parámetro opcional `ahora`
para poder probarlas con una fecha fija; si no se pasa, se usa el momento actual.
"""
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from productos.models import STOCK_BAJO_LIMITE, VarianteProducto
from ventas.models import DetalleVenta, Venta

# Cuántos elementos muestran los paneles del dashboard.
CANTIDAD_TOP_PRODUCTOS = 5
CANTIDAD_ULTIMAS_VENTAS = 5
CANTIDAD_STOCK_BAJO = 5

# Suma de importes que devuelve 0,00 (y no None) cuando no hay ventas.
CERO = Value(Decimal('0.00'))
TIPO_IMPORTE = DecimalField(max_digits=12, decimal_places=2)


# ---------------------------------------------------------------------------
# Rangos de fecha en hora argentina
# ---------------------------------------------------------------------------

def _inicio_del_dia(dia):
    """00:00 hora argentina del día indicado, como fecha y hora con zona."""
    return timezone.make_aware(
        datetime.combine(dia, time.min), timezone.get_default_timezone()
    )


def _fecha_local(ahora=None):
    """Fecha de hoy en hora argentina (o la de `ahora`, si se pasa)."""
    ahora = ahora or timezone.now()
    return timezone.localtime(ahora, timezone.get_default_timezone()).date()


def rango_de_hoy(ahora=None):
    """(inicio, fin) del día actual: desde las 00:00 de hoy hasta las 00:00 de mañana."""
    hoy = _fecha_local(ahora)
    return _inicio_del_dia(hoy), _inicio_del_dia(hoy + timedelta(days=1))


def rango_del_mes(ahora=None):
    """(inicio, fin) del mes calendario actual: desde el día 1 hasta el día 1 del mes siguiente."""
    hoy = _fecha_local(ahora)
    primer_dia = hoy.replace(day=1)
    if primer_dia.month == 12:
        primer_dia_siguiente = date(primer_dia.year + 1, 1, 1)
    else:
        primer_dia_siguiente = date(primer_dia.year, primer_dia.month + 1, 1)
    return _inicio_del_dia(primer_dia), _inicio_del_dia(primer_dia_siguiente)


# ---------------------------------------------------------------------------
# 1. Ventas de hoy
# ---------------------------------------------------------------------------

def ventas_de_hoy(ahora=None):
    """Importe total y unidades vendidas hoy.

    Son DOS consultas a propósito: el importe sale de Venta.total y las
    unidades de DetalleVenta.cantidad. Si se hicieran juntas (uniendo ventas
    con detalles), cada venta aparecería una vez por cada línea y su total se
    sumaría repetido.
    """
    inicio, fin = rango_de_hoy(ahora)
    importe = Venta.objects.filter(fecha__gte=inicio, fecha__lt=fin).aggregate(
        importe=Coalesce(Sum('total'), CERO, output_field=TIPO_IMPORTE),
    )['importe']
    unidades = DetalleVenta.objects.filter(
        venta__fecha__gte=inicio, venta__fecha__lt=fin
    ).aggregate(unidades=Coalesce(Sum('cantidad'), 0))['unidades']
    return {'importe': importe, 'unidades': unidades}


# ---------------------------------------------------------------------------
# 2. Ventas del mes actual
# ---------------------------------------------------------------------------

def ventas_del_mes(ahora=None):
    """Importe total y cantidad de ventas del mes calendario actual (1 consulta).

    No se une con los detalles, así que cada venta se cuenta y se suma una vez.
    """
    inicio, fin = rango_del_mes(ahora)
    return Venta.objects.filter(fecha__gte=inicio, fecha__lt=fin).aggregate(
        importe=Coalesce(Sum('total'), CERO, output_field=TIPO_IMPORTE),
        cantidad=Count('id'),
    )


# ---------------------------------------------------------------------------
# 3. Productos más vendidos del mes
# ---------------------------------------------------------------------------

def productos_mas_vendidos(ahora=None, limite=CANTIDAD_TOP_PRODUCTOS):
    """Los productos con más unidades vendidas en el mes actual (1 consulta).

    Agrupa por PRODUCTO, sumando todas sus variantes (talles y colores).
    Incluye productos inactivos: si se vendieron este mes, la venta fue real.
    Empates: se ordena por nombre y, si también coincide, por id, para que el
    resultado sea siempre el mismo.

    Devuelve una lista de diccionarios: {'producto_id', 'nombre', 'unidades'}.
    """
    inicio, fin = rango_del_mes(ahora)
    filas = (
        DetalleVenta.objects
        .filter(venta__fecha__gte=inicio, venta__fecha__lt=fin)
        .values('variante__producto_id', 'variante__producto__nombre')
        .annotate(unidades=Sum('cantidad'))
        .order_by('-unidades', 'variante__producto__nombre', 'variante__producto_id')
        [:limite]
    )
    return [
        {
            'producto_id': fila['variante__producto_id'],
            'nombre': fila['variante__producto__nombre'],
            'unidades': fila['unidades'],
        }
        for fila in filas
    ]


# ---------------------------------------------------------------------------
# 4. Stock bajo
# ---------------------------------------------------------------------------

def variantes_con_stock_bajo():
    """Variantes con stock bajo, con el MISMO criterio que la pantalla del
    Integrante 1 (productos.views.stock_bajo):

    - stock menor o igual a STOCK_BAJO_LIMITE (incluye las agotadas, stock 0);
    - solo de productos activos;
    - solo variantes no archivadas.

    Devuelve un QuerySet (todavía no consulta la base). Primero las de menos
    stock; a igual stock, por nombre del producto.
    """
    return (
        VarianteProducto.objects
        .filter(stock__lte=STOCK_BAJO_LIMITE, producto__activo=True, archivada=False)
        .select_related('producto')
        .order_by('stock', 'producto__nombre', 'pk')
    )


def stock_bajo(limite=CANTIDAD_STOCK_BAJO):
    """Cantidad total de variantes con stock bajo y las primeras `limite` (2 consultas)."""
    variantes = variantes_con_stock_bajo()
    return {
        'cantidad': variantes.count(),
        'variantes': list(variantes[:limite]),
    }


# ---------------------------------------------------------------------------
# 5. Últimas ventas
# ---------------------------------------------------------------------------

def ultimas_ventas(limite=CANTIDAD_ULTIMAS_VENTAS):
    """Las ventas más recientes (1 consulta, ya trae el usuario que la registró)."""
    return list(
        Venta.objects.select_related('usuario').order_by('-fecha', '-pk')[:limite]
    )
