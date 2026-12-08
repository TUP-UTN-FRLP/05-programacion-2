from django.core.paginator import Paginator

POR_PAGINA = 10


def paginar(request, consulta):
    '''Devuelve solo la página pedida: la base trae de a 10 registros.'''
    return Paginator(consulta, POR_PAGINA).get_page(request.GET.get('page'))
