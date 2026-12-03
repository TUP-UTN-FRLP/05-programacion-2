"""Etiquetas de plantilla para construir enlaces de paginación que conservan los filtros."""

from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def url_pagina(context, parametro, numero):
    """Retorna la query string actual reemplazando `parametro` por `numero`."""
    consulta = context['request'].GET.copy()
    consulta[parametro] = numero
    return f'?{consulta.urlencode()}'
