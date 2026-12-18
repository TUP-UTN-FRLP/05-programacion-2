from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.utils import timezone

from mesas.models import PLANO_ALTO, PLANO_ANCHO, ElementoPlano, Mesa
from mesas.plano import se_tapan

# Cuántos píxeles se mueve un objeto con cada flecha.
PASO = 20

DIRECCIONES = {
    'arriba': (0, -PASO),
    'abajo': (0, PASO),
    'izquierda': (-PASO, 0),
    'derecha': (PASO, 0),
}


def _dentro_del_plano(valor, tamano, limite):
    return max(0, min(valor, limite - tamano))


def proximo_numero():
    """El número que le toca a una mesa nueva: uno más que el mayor."""
    ultima = Mesa.objects.order_by('-numero').first()
    return ultima.numero + 1 if ultima else 1


def eliminar_mesa(mesa):
    if mesa.ocupada:
        raise ValidationError(
            f'No se puede dar de baja la {mesa} porque tiene clientes. Primero liberala.'
        )
    try:
        mesa.delete()
    except ProtectedError:
        raise ValidationError(
            f'No se puede dar de baja la {mesa} porque tiene pedidos. '
            'Si ya no se usa, marcala como cerrada.'
        )


def ubicar_clientes(mesa, personas, sillas_extra=0):
    """El mozo sienta a un grupo en una mesa libre."""
    if not mesa.abierta:
        raise ValidationError(f'La {mesa} está cerrada: no recibe clientes.')
    if mesa.ocupada:
        raise ValidationError(f'La {mesa} ya tiene clientes.')
    if personas < 1:
        raise ValidationError('Tiene que haber al menos 1 persona.')
    if sillas_extra < 0 or sillas_extra > Mesa.MAX_SILLAS_EXTRA:
        raise ValidationError('Se pueden agregar hasta 2 sillas extra.')
    lugares = mesa.capacidad + sillas_extra
    if personas > lugares:
        faltan = personas - lugares
        raise ValidationError(
            f'Faltan {faltan} silla{"s" if faltan > 1 else ""}: '
            'agregá sillas extra o elegí otra mesa.'
        )
    mesa.personas = personas
    mesa.sillas_extra = sillas_extra
    mesa.ocupada_desde = timezone.now()
    mesa.full_clean()
    mesa.save()
    return mesa


def liberar_mesa(mesa):
    """Los clientes se fueron: la mesa vuelve a estar libre."""
    mesa.personas = 0
    mesa.sillas_extra = 0
    mesa.ocupada_desde = None
    mesa.save()
    return mesa


def mover(objeto, direccion):
    """Mueve una mesa o un elemento un paso, sin salirse del plano."""
    if direccion not in DIRECCIONES:
        raise ValidationError('Dirección desconocida.')
    if objeto.pos_x is None or objeto.pos_y is None:
        raise ValidationError(f'La {objeto} no tiene lugar en el plano. Primero buscale lugar.')
    dx, dy = DIRECCIONES[direccion]
    # Primero se calcula la posición candidata; el objeto no cambia hasta comprobarla.
    nuevo_x = _dentro_del_plano(objeto.pos_x + dx, objeto.ancho, PLANO_ANCHO)
    nuevo_y = _dentro_del_plano(objeto.pos_y + dy, objeto.alto, PLANO_ALTO)
    if isinstance(objeto, Mesa):
        candidata = (nuevo_x, nuevo_y, objeto.ancho, objeto.alto)
        otras = Mesa.objects.exclude(pk=objeto.pk).exclude(pos_x=None).exclude(pos_y=None)
        for otra in otras:
            if se_tapan(candidata, (otra.pos_x, otra.pos_y, otra.ancho, otra.alto)):
                raise ValidationError(
                    f'La {objeto} no puede ir ahí: quedaría encima de la {otra} '
                    '(o tan pegada que se pisarían las sillas).'
                )
    objeto.pos_x = nuevo_x
    objeto.pos_y = nuevo_y
    objeto.full_clean()
    objeto.save()
    return objeto


def cambiar_forma(mesa, forma):
    """Cambia la forma; si con la nueva forma tapa a otra mesa, la corre a un lugar libre."""
    if forma not in Mesa.MEDIDAS:
        raise ValidationError('Forma de mesa desconocida.')
    if mesa.en_plano:
        lugar = mesa.lugar_libre(forma)
        if lugar is None:
            raise ValidationError(f'No hay lugar libre en el plano para la {mesa} con esa forma.')
        mesa.pos_x, mesa.pos_y = lugar
    mesa.forma = forma
    mesa.full_clean()
    mesa.save()
    return mesa


def buscar_lugar_para(mesa):
    """Ubica en el plano una mesa que había quedado sin lugar."""
    lugar = mesa.lugar_libre()
    if lugar is None:
        raise ValidationError(
            'El plano está lleno: quitá o achicá algo del plano para hacer lugar.'
        )
    mesa.pos_x, mesa.pos_y = lugar
    mesa.full_clean()
    mesa.save()
    return mesa


def agregar_elemento(tipo):
    if tipo not in ElementoPlano.MEDIDAS_INICIALES:
        raise ValidationError('Tipo de elemento desconocido.')
    ancho, alto = ElementoPlano.MEDIDAS_INICIALES[tipo]
    elemento = ElementoPlano(
        tipo=tipo,
        ancho=ancho,
        alto=alto,
        pos_x=(PLANO_ANCHO - ancho) // 2,
        pos_y=(PLANO_ALTO - alto) // 2,
    )
    elemento.full_clean()
    elemento.save()
    return elemento


def redimensionar_elemento(elemento, paso):
    """Agranda (paso positivo) o achica (negativo) el lado más largo."""
    if elemento.ancho >= elemento.alto:
        elemento.ancho = max(20, min(PLANO_ANCHO, elemento.ancho + paso))
    else:
        elemento.alto = max(20, min(PLANO_ALTO, elemento.alto + paso))
    elemento.pos_x = _dentro_del_plano(elemento.pos_x, elemento.ancho, PLANO_ANCHO)
    elemento.pos_y = _dentro_del_plano(elemento.pos_y, elemento.alto, PLANO_ALTO)
    elemento.full_clean()
    elemento.save()
    return elemento


def girar_elemento(elemento):
    """Pasa de horizontal a vertical y al revés."""
    elemento.ancho, elemento.alto = (
        min(elemento.alto, PLANO_ANCHO),
        min(elemento.ancho, PLANO_ALTO),
    )
    elemento.pos_x = _dentro_del_plano(elemento.pos_x, elemento.ancho, PLANO_ANCHO)
    elemento.pos_y = _dentro_del_plano(elemento.pos_y, elemento.alto, PLANO_ALTO)
    elemento.full_clean()
    elemento.save()
    return elemento
