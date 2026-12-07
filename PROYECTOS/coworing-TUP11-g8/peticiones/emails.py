import logging
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags

logger = logging.getLogger(__name__)


def _datos_peticion(peticion):
    """Extrae y normaliza los datos de la petición/reserva y su solicitante."""
    solicitante = peticion.solicitante
    nombre_usuario = (
        solicitante.get_full_name().strip()
        if solicitante and solicitante.get_full_name()
        else getattr(solicitante, "username", "")
    )
    email_destino = (getattr(solicitante, "email", "") or "").strip()

    if peticion.espacio:
        espacio_texto = f"{peticion.espacio.codigo} — {peticion.espacio.nombre}"
    else:
        espacio_texto = "Sin espacio específico"

    evaluador_nombre = ""
    if peticion.evaluado_por:
        evaluador_nombre = (
            peticion.evaluado_por.get_full_name().strip()
            or peticion.evaluado_por.username
        )

    return {
        "peticion": peticion,
        "nombre_usuario": nombre_usuario,
        "email_destino": email_destino,
        "espacio_texto": espacio_texto,
        "evaluador_nombre": evaluador_nombre,
    }


def enviar_correo_confirmacion_peticion(peticion):
    """
    Envía al email del solicitante el correo de confirmación de la reserva/petición
    con todos los datos relevantes.
    """
    contexto = _datos_peticion(peticion)
    destinatario = contexto["email_destino"]

    if not destinatario:
        logger.warning(
            "Petición #%s sin correo electrónico en solicitante; no se envía confirmación.",
            peticion.pk,
        )
        return False

    asunto = f"[NexoWork] Confirmación de reserva/petición #{peticion.pk} — {peticion.asunto}"
    html_mensaje = render_to_string("peticiones/emails/confirmacion_peticion.html", contexto)
    texto_plano = strip_tags(html_mensaje)

    try:
        correo = EmailMultiAlternatives(
            subject=asunto,
            body=texto_plano,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[destinatario],
        )
        correo.attach_alternative(html_mensaje, "text/html")
        correo.send(fail_silently=False)
        return True
    except Exception:
        logger.exception(
            "Error al enviar correo de confirmación de petición #%s a %s",
            peticion.pk,
            destinatario,
        )
        return False


def enviar_correo_cancelacion_peticion(peticion):
    """
    Envía al email del solicitante el correo de cancelación de la reserva/petición
    con todos los datos correspondientes.
    """
    contexto = _datos_peticion(peticion)
    destinatario = contexto["email_destino"]

    if not destinatario:
        logger.warning(
            "Petición #%s sin correo electrónico en solicitante; no se envía cancelación.",
            peticion.pk,
        )
        return False

    asunto = f"[NexoWork] Cancelación de reserva/petición #{peticion.pk} — {peticion.asunto}"
    html_mensaje = render_to_string("peticiones/emails/cancelacion_peticion.html", contexto)
    texto_plano = strip_tags(html_mensaje)

    try:
        correo = EmailMultiAlternatives(
            subject=asunto,
            body=texto_plano,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[destinatario],
        )
        correo.attach_alternative(html_mensaje, "text/html")
        correo.send(fail_silently=False)
        return True
    except Exception:
        logger.exception(
            "Error al enviar correo de cancelación de petición #%s a %s",
            peticion.pk,
            destinatario,
        )
        return False