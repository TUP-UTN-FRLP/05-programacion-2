from django.utils.cache import add_never_cache_headers


class SinCacheMiddleware:
    '''Pide al navegador que no guarde copias de las páginas.

    Así, al ir hacia atrás, se vuelve a consultar al servidor y no se
    muestra una página vieja (por ejemplo, después de cerrar sesión).'''

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        add_never_cache_headers(response)
        return response
