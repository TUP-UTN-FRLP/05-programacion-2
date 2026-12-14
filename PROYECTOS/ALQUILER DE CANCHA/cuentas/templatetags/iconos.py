from django import template
from django.utils.safestring import mark_safe

register = template.Library()

_ATRIBUTOS = 'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"'

_ICONOS = {
    'dashboard': f'<svg {_ATRIBUTOS}><rect x="3" y="3" width="7" height="9"/><rect x="14" y="3" width="7" height="5"/><rect x="14" y="12" width="7" height="9"/><rect x="3" y="16" width="7" height="5"/></svg>',
    'reservas': f'<svg {_ATRIBUTOS}><rect x="3" y="5" width="18" height="16" rx="2"/><line x1="3" y1="10" x2="21" y2="10"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="16" y1="2" x2="16" y2="6"/></svg>',
    'canchas': f'<svg {_ATRIBUTOS}><rect x="3" y="5" width="18" height="14" rx="1"/><circle cx="12" cy="12" r="3"/><line x1="12" y1="5" x2="12" y2="9"/><line x1="12" y1="15" x2="12" y2="19"/></svg>',
    'clientes': f'<svg {_ATRIBUTOS}><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-8 8-8s8 3.6 8 8"/></svg>',
    'geografia': f'<svg {_ATRIBUTOS}><path d="M12 22s7-6.3 7-12a7 7 0 1 0-14 0c0 5.7 7 12 7 12z"/><circle cx="12" cy="10" r="2.5"/></svg>',
    'perfil': f'<svg {_ATRIBUTOS}><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-8 8-8s8 3.6 8 8"/></svg>',
    'salir': f'<svg {_ATRIBUTOS}><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>',
    'editar': f'<svg {_ATRIBUTOS}><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>',
    'eliminar': f'<svg {_ATRIBUTOS}><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg>',
    'buscar': f'<svg {_ATRIBUTOS}><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>',
    'check': f'<svg {_ATRIBUTOS}><polyline points="20 6 9 17 4 12"/></svg>',
    'alerta': f'<svg {_ATRIBUTOS}><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
    'reloj': f'<svg {_ATRIBUTOS}><circle cx="12" cy="12" r="9"/><polyline points="12 7 12 12 15.5 14"/></svg>',
    'menu': f'<svg {_ATRIBUTOS}><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/></svg>',
    'cerrar': f'<svg {_ATRIBUTOS}><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>',
    'colapsar': f'<svg {_ATRIBUTOS}><polyline points="15 18 9 12 15 6"/></svg>',
    'expandir': f'<svg {_ATRIBUTOS}><polyline points="9 18 15 12 9 6"/></svg>',
    'candado': f'<svg {_ATRIBUTOS}><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>',
    'flecha-derecha': f'<svg {_ATRIBUTOS}><line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/></svg>',
    'mas': f'<svg {_ATRIBUTOS}><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>',
}

_ISOTIPO = '''
<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg">
    <rect x="1" y="1" width="46" height="46" rx="12" fill="#06172E"/>
    <rect x="1" y="1" width="46" height="46" rx="12" fill="none" stroke="#16B8F5" stroke-width="2"/>
    <rect x="10" y="26" width="28" height="15" rx="1.5" fill="none" stroke="#FFFFFF" stroke-width="1.6"/>
    <line x1="24" y1="26" x2="24" y2="41" stroke="#FFFFFF" stroke-width="1.6"/>
    <circle cx="24" cy="33.5" r="3.2" fill="none" stroke="#FFFFFF" stroke-width="1.6"/>
    <circle cx="24" cy="17" r="7.2" fill="#FFFFFF"/>
    <path d="M24 11.5l2.4 1.7-.9 2.8h-3l-.9-2.8Z" fill="#06172E"/>
    <path d="M19 15.5l2.6-.4M29 15.5l-2.6-.4M20.8 22l1.1-2.7M27.2 22l-1.1-2.7" stroke="#06172E" stroke-width="1"/>
    <path d="M14 20c3-5 5-8.5 10-10" stroke="#087BEA" stroke-width="2.2" fill="none" stroke-linecap="round"/>
</svg>
'''.strip()


def _con_clase(svg, clase):
    if clase:
        return svg.replace('<svg ', f'<svg class="{clase}" ', 1)
    return svg


@register.simple_tag
def icono(nombre, clase=''):
    svg = _ICONOS.get(nombre)
    if not svg:
        return ''
    return mark_safe(_con_clase(svg, clase))


@register.simple_tag
def isotipo(clase=''):
    return mark_safe(_con_clase(_ISOTIPO, clase))
