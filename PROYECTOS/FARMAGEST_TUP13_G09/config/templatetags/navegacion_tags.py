from django import template
from django.urls import reverse, NoReverseMatch

register = template.Library()


@register.simple_tag
def url_segura(nombre_url):
    try:
        return reverse(nombre_url)
    except NoReverseMatch:
        return ''