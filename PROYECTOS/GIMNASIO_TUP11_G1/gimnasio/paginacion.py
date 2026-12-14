from django.core.paginator import Paginator
from django.db.models import F

POR_PAGINA = 10


def paginar(request, consulta, por_pagina=POR_PAGINA, parametro='page'):
    '''Devuelve solo la página pedida: la base trae de a 10 registros.

    Agrega "enlaces": los números de página con su dirección, que conserva
    los filtros. Los "…" van sin dirección.'''
    paginador = Paginator(consulta, por_pagina)
    pagina = paginador.get_page(request.GET.get(parametro))
    pagina.enlaces = []
    for numero in paginador.get_elided_page_range(
        pagina.number, on_each_side=1, on_ends=1
    ):
        datos = request.GET.copy()
        datos[parametro] = numero
        es_numero = numero != paginador.ELLIPSIS
        pagina.enlaces.append(
            (numero, f'?{datos.urlencode()}' if es_numero else '')
        )
    return pagina


def ordenar(request, consulta, columnas, defecto):
    '''Ordena por la columna elegida: ?orden=apellido o ?orden=-apellido.

    Solo acepta las columnas permitidas; si no, usa el orden por defecto.'''
    orden = request.GET.get('orden', '')
    if orden.removeprefix('-') not in columnas:
        orden = defecto
    campos = []
    for campo in columnas[orden.removeprefix('-')]:
        campo = F(campo) if isinstance(campo, str) else campo
        campos.append(campo.desc() if orden.startswith('-') else campo.asc())
    request.orden = orden
    return consulta.order_by(*campos, 'pk')
