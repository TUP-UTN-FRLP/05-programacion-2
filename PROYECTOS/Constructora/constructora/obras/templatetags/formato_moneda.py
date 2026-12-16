from django import template

register = template.Library()


@register.filter
def formato_usd(valor):
    """Formatea montos con punto como separador de miles (ej. 96000 -> 96.000, 1847.22 -> 1.847,22)."""
    if valor is None or valor == '':
        return '0'
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return valor
    if numero.is_integer():
        return f'{int(numero):,}'.replace(',', '.')
    entero, decimal = f'{numero:.2f}'.split('.')
    entero_fmt = f'{int(entero):,}'.replace(',', '.')
    return f'{entero_fmt},{decimal}'
