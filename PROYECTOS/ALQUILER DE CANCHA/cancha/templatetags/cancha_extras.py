from django import template

register = template.Library()

DEPORTES = {
    'futbol': ('⚽', 'success'),
    'tenis': ('🎾', 'warning'),
    'basquet': ('🏀', 'danger'),
    'basquetbol': ('🏀', 'danger'),
    'voley': ('🏐', 'primary'),
    'padel': ('🎾', 'info'),
}

def _buscar(deporte):
    clave = (deporte or '').strip().lower()
    for nombre, datos in DEPORTES.items():
        if nombre in clave:
            return datos
    return ('🏟️', 'secondary')

@register.filter
def deporte_icono(deporte):
    return _buscar(deporte)[0]

@register.filter
def deporte_color(deporte):
    return _buscar(deporte)[1]
