'''Reconoce el navegador y el sistema desde los que se inicia sesión.'''

# El orden importa: Opera y Edge también dicen "Chrome" en su firma
NAVEGADORES = [
    ('OPR/', 'Opera'), ('Edg', 'Edge'), ('Firefox/', 'Firefox'),
    ('Chrome/', 'Chrome'), ('Safari/', 'Safari'),
]
SISTEMAS = [
    ('Windows', 'Windows'), ('Android', 'Android'), ('iPhone', 'iPhone'),
    ('iPad', 'iPad'), ('Mac OS', 'Mac'), ('Linux', 'Linux'),
]


def buscar(firma, opciones):
    for texto, nombre in opciones:
        if texto in firma:
            return nombre
    return 'desconocido'


def nombre_navegador(request):
    firma = request.META.get('HTTP_USER_AGENT', '')
    return f'{buscar(firma, NAVEGADORES)} en {buscar(firma, SISTEMAS)}'
