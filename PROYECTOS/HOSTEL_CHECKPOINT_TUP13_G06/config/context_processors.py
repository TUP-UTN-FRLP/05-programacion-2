"""
Datos que necesitan todos los templates.

Un context processor es una función que recibe el request y devuelve un diccionario:
Django lo suma al contexto de cada template (como hace "auth" con user).
Se registra en settings.TEMPLATES["OPTIONS"]["context_processors"].
"""

from django.conf import settings


def contacto(request):
    """Mail, WhatsApp, dirección, horarios y datos para transferir del complejo (D-64, D-66)."""
    return {
        "contacto_email": settings.CONTACTO_EMAIL,
        "contacto_whatsapp": settings.CONTACTO_WHATSAPP,
        "contacto_direccion": settings.CONTACTO_DIRECCION,
        "hora_ingreso": settings.HORA_INGRESO,
        "hora_egreso": settings.HORA_EGRESO,
        "pago_alias": settings.PAGO_ALIAS,
        "pago_titular": settings.PAGO_TITULAR,
    }
