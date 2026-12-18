"""Las cuentas del dueño: cuánto entró, cuánto salió y cuánto quedó (D-85, D-87).

Este módulo solo lee la base: nunca guarda nada. Los sueldos no se cargan, se calculan
por cada día trabajado y solo hasta hoy. Todas las funciones aceptan `hoy` para poder
probarlas con una fecha fija.
"""
import calendar
from datetime import timedelta
from decimal import Decimal

from django.db.models import Q, Sum
from django.utils import timezone

from habitaciones.precios import redondear
from reservas.models import Pago, Reserva

from .models import Empleado, Gasto

CERO = Decimal("0")
NOMBRE_SUELDOS = "Sueldos"
MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]
MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
DIAS_POR_SEMANA = 31  # hasta este largo, el gráfico va por semana; si no, por mes


# ---------------------------------------------------------------- cómo se escribe y qué período se mira

def fecha_corta(dia):
    """Un día como se dice acá: 5/12/2026."""
    return f"{dia.day}/{dia.month}/{dia.year}"


def mes_actual(hoy=None):
    """Del día 1 de este mes a hoy."""
    hoy = hoy or timezone.localdate()
    return hoy.replace(day=1), hoy


def mes_pasado(hoy=None):
    """Del día 1 al último día del mes anterior."""
    hoy = hoy or timezone.localdate()
    ultimo = hoy.replace(day=1) - timedelta(days=1)
    return ultimo.replace(day=1), ultimo


def este_anio(hoy=None):
    """Del 1 de enero a hoy."""
    hoy = hoy or timezone.localdate()
    return hoy.replace(month=1, day=1), hoy


def atajos(desde, hasta, hoy=None):
    """Los tres botones de período; `consulta` es el texto que va después del signo ? del enlace."""
    lista = []
    for texto, (d, h) in (
        ("Este mes", mes_actual(hoy)),
        ("Mes pasado", mes_pasado(hoy)),
        ("Este año", este_anio(hoy)),
    ):
        lista.append({
            "texto": texto,
            "consulta": f"desde={d.isoformat()}&hasta={h.isoformat()}",
            "activo": (d, h) == (desde, hasta),
        })
    return lista


def periodo(desde, hasta, hoy=None):
    """El período en palabras: "Diciembre, hasta hoy" o "Del 1/11 al 30/11"."""
    hoy = hoy or timezone.localdate()
    if (desde, hasta) == mes_actual(hoy):
        return f"{MESES[hoy.month - 1].capitalize()}, hasta hoy"
    if desde.year == hasta.year == hoy.year:
        return f"Del {desde.day}/{desde.month} al {hasta.day}/{hasta.month}"
    return f"Del {fecha_corta(desde)} al {fecha_corta(hasta)}"


# ---------------------------------------------------------------- sueldos

def _sueldo_sin_redondear(empleado, desde, hasta, hoy):
    """Sueldo del rango sin redondear: por cada tramo de un mes con el mismo sueldo, sueldo × días / días del mes.

    Cuenta solo los días trabajados (ingreso y egreso incluidos) y nunca pasa de hoy.
    """
    fin = min(hasta, hoy)
    if empleado.fecha_egreso:
        fin = min(fin, empleado.fecha_egreso)
    inicio = max(desde, empleado.fecha_ingreso)
    if inicio > fin:
        return CERO  # todavía no entró, ya se fue, o el rango es del futuro
    cambios = sorted(c.desde for c in empleado.cambios_sueldo.all())
    total = CERO
    mes = inicio.replace(day=1)
    while mes <= fin:
        dias_del_mes = calendar.monthrange(mes.year, mes.month)[1]
        primero = max(inicio, mes)
        ultimo = min(fin, mes.replace(day=dias_del_mes))
        # Un tramo nuevo empieza el primer día y cada vez que cambia el sueldo.
        comienzos = [primero] + [d for d in cambios if primero < d <= ultimo]
        for n, comienzo in enumerate(comienzos):
            termina = comienzos[n + 1] - timedelta(days=1) if n + 1 < len(comienzos) else ultimo
            dias = (termina - comienzo).days + 1
            total += empleado.sueldo_en(comienzo) * dias / dias_del_mes
        mes += timedelta(days=dias_del_mes)  # el día 1 del mes siguiente
    return total


def sueldo_devengado(empleado, desde, hasta, hoy=None):
    """Lo que ganó un empleado en el rango, hasta hoy. Se redondea una sola vez, a pesos."""
    hoy = hoy or timezone.localdate()
    return redondear(_sueldo_sin_redondear(empleado, desde, hasta, hoy))


def _empleados_del_rango(desde, hasta, hoy):
    """Quienes trabajaron algún día del rango (hasta hoy), incluidos los dados de baja."""
    return list(
        Empleado.objects.filter(fecha_ingreso__lte=min(hasta, hoy))
        .filter(Q(fecha_egreso__isnull=True) | Q(fecha_egreso__gte=desde))
        .prefetch_related("cambios_sueldo")
    )


def _filas_de_sueldos(empleados, desde, hasta, hoy):
    """{"filas": [{"empleado", "monto"}], "total"} para esos empleados."""
    filas = [
        {"empleado": e, "monto": sueldo_devengado(e, desde, hasta, hoy)} for e in empleados
    ]
    filas = [fila for fila in filas if fila["monto"] > 0]  # quien no cobra no aparece en la cuenta
    return {"filas": filas, "total": sum((f["monto"] for f in filas), CERO)}


def sueldos(desde, hasta, hoy=None):
    """Sueldos de cada empleado y el total del rango. Sin empleados, el total es 0."""
    hoy = hoy or timezone.localdate()
    return _filas_de_sueldos(_empleados_del_rango(desde, hasta, hoy), desde, hasta, hoy)


# ---------------------------------------------------------------- lo que se lee de la base

def _leer_cobros(desde, hasta):
    """[(día, medio, tipo, monto)] de los pagos y las devoluciones."""
    pagos = (
        Pago.objects.filter(fecha__range=(desde, hasta))
        .order_by().values("fecha", "medio", "tipo").annotate(monto=Sum("monto"))
    )
    return [(p["fecha"], p["medio"], p["tipo"], p["monto"]) for p in pagos]


def _leer_gastos(desde, hasta):
    """[(día, categoría, monto)] sin los gastos anulados."""
    gastos_ = (
        Gasto.objects.filter(fecha__range=(desde, hasta), anulado=False)
        .order_by().values("fecha", "categoria__nombre").annotate(monto=Sum("monto"))
    )
    return [(g["fecha"], g["categoria__nombre"], g["monto"]) for g in gastos_]


# ---------------------------------------------------------------- armar los resultados

def _armar_ingresos(cobros):
    """Cobrado, devuelto, total y la plata por forma de pago, a partir de las filas leídas."""
    cobrado = sum((m for _, _, tipo, m in cobros if tipo == Pago.COBRO), CERO)
    devuelto = sum((m for _, _, tipo, m in cobros if tipo == Pago.DEVOLUCION), CERO)
    neto_por_medio = {clave: CERO for clave, _ in Reserva.FORMAS_DE_PAGO}
    for _, medio, tipo, monto in cobros:
        neto_por_medio[medio] += monto if tipo == Pago.COBRO else -monto
    positivas = sum((m for m in neto_por_medio.values() if m > 0), CERO)
    por_medio = []
    for clave, etiqueta in Reserva.FORMAS_DE_PAGO:  # siempre las dos, en el mismo orden
        monto = neto_por_medio[clave]
        porcentaje = int(redondear(monto * 100 / positivas)) if monto > 0 and positivas > 0 else 0
        por_medio.append({"medio": clave, "etiqueta": etiqueta, "monto": monto, "porcentaje": porcentaje})
    return {"cobrado": cobrado, "devuelto": devuelto, "total": cobrado - devuelto, "por_medio": por_medio}


def _armar_gastos(gastos_cargados, total_sueldos):
    """"Sueldos" primero (si hay) y después cada categoría, de mayor a menor."""
    por_categoria = {}
    for _, nombre, monto in gastos_cargados:
        por_categoria[nombre] = por_categoria.get(nombre, CERO) + monto
    filas = [{"nombre": n, "monto": m} for n, m in sorted(por_categoria.items(), key=lambda par: -par[1])]
    if total_sueldos > 0:
        filas.insert(0, {"nombre": NOMBRE_SUELDOS, "monto": total_sueldos})
    return {"filas": filas, "total": sum((f["monto"] for f in filas), CERO)}


def ingresos(desde, hasta):
    """Plata cobrada menos devoluciones, por fecha de pago."""
    return _armar_ingresos(_leer_cobros(desde, hasta))


def gastos(desde, hasta, hoy=None):
    """Lo que salió: los sueldos (calculados, hasta hoy) y los gastos cargados que no están anulados."""
    return _armar_gastos(_leer_gastos(desde, hasta), sueldos(desde, hasta, hoy)["total"])


# ---------------------------------------------------------------- gráfico

def _cortes(desde, hasta):
    """Cómo se parte el rango para el gráfico: [(inicio, fin, etiqueta, nombre)].

    Hasta 31 días va por semana (lunes a domingo, recortada al rango); si no, por mes.
    """
    cortes = []
    inicio = desde
    por_semana = (hasta - desde).days + 1 <= DIAS_POR_SEMANA
    while inicio <= hasta:
        if por_semana:
            fin = min(hasta, inicio + timedelta(days=6 - inicio.weekday()))
            if fin == inicio:
                etiqueta, nombre = f"{inicio.day}", f"El {inicio.day}/{inicio.month}"
            else:
                etiqueta = f"{inicio.day} al {fin.day}"
                nombre = f"Del {inicio.day}/{inicio.month} al {fin.day}/{fin.month}"
        else:
            ultimo = inicio.replace(day=calendar.monthrange(inicio.year, inicio.month)[1])
            fin = min(hasta, ultimo)
            etiqueta = MESES_CORTOS[inicio.month - 1]
            nombre = f"{MESES[inicio.month - 1]} de {inicio.year}"
        cortes.append((inicio, fin, etiqueta, nombre))
        inicio = fin + timedelta(days=1)
    return cortes


def _alto(monto, tope):
    """Altura de la columna, de 0 a 100: un monto positivo mide al menos 1; uno negativo, 0."""
    if monto <= 0 or tope <= 0:
        return 0
    return max(1, int(monto * 100 / tope))


def _grupos(desde, hasta, cobros, gastos_cargados, empleados, hoy):
    """Ingresos y egresos de cada semana (o mes) del rango, con la altura de sus columnas.

    Los sueldos se reparten redondeando lo acumulado: así la suma de los grupos da
    exactamente el total del rango.
    """
    ya_sumado = {e.pk: CERO for e in empleados}
    grupos = []
    for inicio, fin, etiqueta, nombre in _cortes(desde, hasta):
        entro = sum(
            (m if tipo == Pago.COBRO else -m for dia, _, tipo, m in cobros if inicio <= dia <= fin), CERO
        )
        salio = sum((m for dia, _, m in gastos_cargados if inicio <= dia <= fin), CERO)
        for empleado in empleados:
            acumulado = redondear(_sueldo_sin_redondear(empleado, desde, fin, hoy))
            salio += acumulado - ya_sumado[empleado.pk]
            ya_sumado[empleado.pk] = acumulado
        grupos.append({
            "etiqueta": etiqueta, "nombre": nombre,
            "ingresos": entro, "egresos": salio, "neto": entro - salio,
        })
    tope = max([g[campo] for g in grupos for campo in ("ingresos", "egresos")] + [CERO])
    for grupo in grupos:
        grupo["alto_ingresos"] = _alto(grupo["ingresos"], tope)
        grupo["alto_egresos"] = _alto(grupo["egresos"], tope)
    return grupos, tope


def resumen(desde, hasta, hoy=None):
    """Todo junto para la pantalla Números: ingresos, gastos, neto, y los grupos del gráfico.

    Trae todo del rango una sola vez y lo agrupa en Python (pocas consultas).
    """
    hoy = hoy or timezone.localdate()
    cobros = _leer_cobros(desde, hasta)
    gastos_cargados = _leer_gastos(desde, hasta)
    empleados = _empleados_del_rango(desde, hasta, hoy)
    total_sueldos = _filas_de_sueldos(empleados, desde, hasta, hoy)["total"]
    entradas = _armar_ingresos(cobros)
    salidas = _armar_gastos(gastos_cargados, total_sueldos)
    grupos, tope = _grupos(desde, hasta, cobros, gastos_cargados, empleados, hoy)
    return {
        "ingresos": entradas,
        "gastos": salidas,
        "neto": entradas["total"] - salidas["total"],
        # Qué parte de lo que entró quedó, en %; None si no entró nada
        "margen": int(redondear((entradas["total"] - salidas["total"]) * 100 / entradas["total"]))
        if entradas["total"] > 0 else None,
        "grupos": grupos,
        "tope": tope,
    }
