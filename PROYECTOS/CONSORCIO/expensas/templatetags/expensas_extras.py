from django import template

from expensas import servicios

register = template.Library()


@register.filter
def nombre_usuario(usuario):
    """{{ cupon.pagado_por|nombre_usuario }} → el nombre del propietario o inquilino."""
    return servicios.nombre_de_usuario(usuario)
