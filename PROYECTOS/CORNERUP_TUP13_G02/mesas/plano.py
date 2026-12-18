"""Cálculos para dibujar el plano del salón (sin JavaScript)."""
import math

# Tamaño del plano del salón, en píxeles.
PLANO_ANCHO = 660
PLANO_ALTO = 600

TAMANO_SILLA = 14
SEPARACION_SILLA = 10

# Para ubicar mesas nuevas: margen contra el borde del plano, espacio mínimo
# entre dos objetos (para que las sillas no se pisen) y paso de búsqueda.
BORDE = 14
SEPARACION = 34
PASO_BUSQUEDA = 4


def se_tapan(a, b, separacion=SEPARACION):
    """a y b son rectángulos (x, y, ancho, alto). True si se pisan o quedan demasiado cerca."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return (
        ax < bx + bw + separacion and bx < ax + aw + separacion
        and ay < by + bh + separacion and by < ay + ah + separacion
    )


def entra_en_el_plano(x, y, ancho, alto):
    return 0 <= x and 0 <= y and x + ancho <= PLANO_ANCHO and y + alto <= PLANO_ALTO


def buscar_lugar(ancho, alto, ocupados):
    """Primer lugar libre (de arriba a la izquierda) para un objeto de ese tamaño.

    Devuelve (x, y) o None si el plano está lleno.
    """
    for y in range(BORDE, PLANO_ALTO - BORDE - alto + 1, PASO_BUSQUEDA):
        x = BORDE
        while x <= PLANO_ANCHO - BORDE - ancho:
            choque = next((o for o in ocupados if se_tapan((x, y, ancho, alto), o)), None)
            if choque is None:
                return x, y
            x = max(x + PASO_BUSQUEDA, choque[0] + choque[2] + SEPARACION)
    return None


def acomodar(x, y, ancho, alto, ocupados):
    """Deja el objeto donde está si entra y no tapa a nadie.

    Si se sale del plano, primero prueba correrlo lo justo para que entre; si así
    tapa a otro objeto, le busca el primer lugar libre.
    """
    if x is not None and y is not None:
        candidatos = [
            (x, y),
            (max(0, min(x, PLANO_ANCHO - ancho)), max(0, min(y, PLANO_ALTO - alto))),
        ]
        for cx, cy in candidatos:
            if entra_en_el_plano(cx, cy, ancho, alto) and not any(
                se_tapan((cx, cy, ancho, alto), o) for o in ocupados
            ):
                return cx, cy
    return buscar_lugar(ancho, alto, ocupados)


def sillas_de(mesa):
    """Posición de cada silla alrededor de la mesa, relativa a la mesa."""
    total = mesa.capacidad + mesa.sillas_extra
    radio_x = mesa.ancho / 2 + SEPARACION_SILLA
    radio_y = mesa.alto / 2 + SEPARACION_SILLA
    sillas = []
    for i in range(total):
        angulo = 2 * math.pi * i / total - math.pi / 2
        sillas.append({
            'x': round(mesa.ancho / 2 + radio_x * math.cos(angulo) - TAMANO_SILLA / 2),
            'y': round(mesa.alto / 2 + radio_y * math.sin(angulo) - TAMANO_SILLA / 2),
            'extra': i >= mesa.capacidad,
        })
    return sillas


def estado_de(mesa):
    if not mesa.abierta:
        return 'cerrada'
    if mesa.ocupada:
        return 'ocupada'
    return 'libre'


def mesas_del_plano(mesas, seleccionada=None):
    """Solo las mesas que tienen lugar en el plano."""
    resultado = []
    for mesa in mesas:
        if not mesa.en_plano:
            continue
        resultado.append({
            'mesa': mesa,
            'estado': estado_de(mesa),
            'elegida': seleccionada is not None and mesa.pk == seleccionada.pk,
            'sillas': sillas_de(mesa),
        })
    return resultado
