"""Lógica de negocio de la app cliente."""
from django.core.exceptions import ValidationError

ZONA_ACTUAL = 'actual'
ZONA_RESIDENCIA = 'residencia'


def ciudad_para_busqueda(cliente, zona=ZONA_ACTUAL):
    """Devuelve la ciudad en la que hay que buscar canchas para este cliente.

    zona='actual'     -> donde está ahora (si no la cargó, se usa donde vive)
    zona='residencia' -> donde vive

    Lanza ValidationError si el cliente no tiene ninguna ciudad cargada.

    Cuando la app de canchas esté lista, la búsqueda se completa con una línea,
    por ejemplo:  Cancha.objects.filter(sede__ciudad=ciudad_para_busqueda(cliente))
    """
    if zona == ZONA_RESIDENCIA:
        ciudad = cliente.ciudad
    else:
        ciudad = cliente.zona_de_busqueda

    if ciudad is None:
        raise ValidationError(
            'El cliente no tiene ciudad cargada. Editá el cliente para poder buscar canchas.')
    return ciudad
