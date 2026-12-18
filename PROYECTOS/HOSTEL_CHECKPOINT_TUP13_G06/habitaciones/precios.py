"""Precios por fechas: qué temporada rige cada día y cuánto sale la noche (D-77).

Son funciones simples. Para no repetir consultas, se buscan las temporadas una
sola vez con `temporadas_entre` y después se consultan en memoria.
"""

from decimal import ROUND_HALF_UP, Decimal

from .models import Temporada

# Así empieza el nombre del precio que carga una promoción en "Precios por fechas"
PREFIJO_PROMOCION = "Promo: "


def redondear(monto):
    """Redondea a pesos enteros (0,5 sube)."""
    return Decimal(monto).quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def en_pesos(monto):
    """El monto con puntos de miles, para los textos que arma Python: 43200 -> $ 43.200.

    El espacio es "duro" (de los que no se cortan): así el $ y el número no quedan en renglones distintos.
    """
    return "$\u00a0" + f"{redondear(monto):,}".replace(",", ".")


def temporadas_entre(desde, hasta):
    """Temporadas que tocan algún día entre `desde` y `hasta` (ambos inclusive). Una sola consulta."""
    return list(Temporada.objects.filter(desde__lte=hasta, hasta__gte=desde))


def temporada_del_dia(temporadas, dia):
    """La temporada que rige ese día: la de menos días; si empatan, la más nueva. None si no hay."""
    candidatas = [t for t in temporadas if t.desde <= dia <= t.hasta]
    if not candidatas:
        return None
    return min(candidatas, key=lambda t: (t.dias, -t.pk))


def sin_promociones(temporadas):
    """Las mismas temporadas sin las que cargó una promoción: con ellas se sabe cuánto saldría sin el descuento."""
    return [t for t in temporadas if not t.nombre.startswith(PREFIJO_PROMOCION)]


def precio_de_la_noche(habitacion, dia, temporadas):
    """Precio de la noche de ese día: el de la habitación más o menos el ajuste de la temporada."""
    temporada = temporada_del_dia(temporadas, dia)
    ajuste = temporada.ajuste if temporada else 0
    return redondear(habitacion.precio_noche * (100 + ajuste) / 100)
