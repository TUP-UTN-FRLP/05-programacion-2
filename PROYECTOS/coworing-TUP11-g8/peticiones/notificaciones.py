"""
Notificaciones por correo electrónico de la aplicación peticiones.

Regla 6 de cátedra: al aceptar una reserva, el sistema envía automáticamente un
correo de confirmación al usuario solicitante (`django.core.mail`).
"""

import logging
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from base.models import ConfiguracionEmpresa
from .emails import _datos_peticion

logger = logging.getLogger(__name__)


def formatear_precio(valor):
    """Formato argentino: punto para miles y coma para decimales (ej. 28.000,00)."""
    return f'{valor:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def enviar_confirmacion_reserva(peticion):
    """
    Envía al solicitante el correo de confirmación de una reserva ACEPTADA.

    Retorna True si el correo se entregó al backend de correo y False si no
    correspondía enviarlo o si falló el envío. Un fallo del correo no revierte
    la aceptación: la reserva ya quedó registrada.
    """
    if peticion.estado != peticion.EstadoPeticion.ACEPTADA or not peticion.es_reserva_con_horario:
        return False

    destinatario = peticion.solicitante.email
    if not destinatario:
        return False

    empresa = ConfiguracionEmpresa.vigente()
    nombre_empresa = empresa.nombre_comercial if empresa else 'MiOfi Coworking'
    remitente = empresa.email_institucional if empresa else settings.DEFAULT_FROM_EMAIL

    espacio = peticion.espacio
    hora_fin = f'{peticion.hora_fin:%H:%M}' if peticion.hora_fin else 'fin del día'
    lineas = [
        f'Hola {peticion.solicitante.get_full_name()}:',
        '',
        f'Su reserva en {nombre_empresa} fue ACEPTADA.',
        '',
        f'Espacio: {espacio.codigo} - {espacio.nombre} (piso {espacio.piso})',
        f'Fecha: {peticion.fecha_solicitada:%d/%m/%Y}',
        f'Horario: {peticion.hora_inicio:%H:%M} a {hora_fin} hs ({peticion.horas} h)',
        f'Personas: {peticion.cantidad_personas}',
    ]
    if peticion.precio_estimado is not None:
        lineas.append(f'Precio estimado: ${formatear_precio(peticion.precio_estimado)}')
    if peticion.observacion_resolucion:
        lineas += ['', f'Observación de la administración: {peticion.observacion_resolucion}']
    if empresa:
        lineas += ['', f'Dirección: {empresa.direccion_sede}', f'Teléfono: {empresa.telefono_contacto}']
    lineas += ['', 'Lo esperamos.', nombre_empresa]

    try:
        send_mail(
            subject=f'Reserva confirmada: {espacio.nombre} el {peticion.fecha_solicitada:%d/%m/%Y}',
            message='\n'.join(lineas),
            from_email=remitente,
            recipient_list=[destinatario],
            html_message=render_to_string(
                'peticiones/emails/confirmacion_peticion.html', _datos_peticion(peticion)
            ),
        )
    except Exception:
        logger.exception('No se pudo enviar el correo de la reserva #%s', peticion.pk)
        return False
    return True


def enviar_respuesta_consulta(consulta):
    """
    Avisa por correo al usuario que su consulta fue respondida.

    Retorna True si el correo se entregó al backend de correo. Un fallo no
    revierte la respuesta, que queda visible en el panel del usuario.
    """
    if consulta.estado != consulta.EstadoPeticion.RESPONDIDA:
        return False
    destinatario = consulta.solicitante.email
    if not destinatario:
        return False

    empresa = ConfiguracionEmpresa.vigente()
    nombre_empresa = empresa.nombre_comercial if empresa else 'MiOfi Coworking'
    remitente = empresa.email_institucional if empresa else settings.DEFAULT_FROM_EMAIL
    lineas = [
        f'Hola {consulta.solicitante.get_full_name()}:',
        '',
        f'La administración de {nombre_empresa} respondió su consulta "{consulta.asunto}".',
        '',
        'Respuesta:',
        consulta.respuesta,
        '',
        'También puede verla en su Espacio de trabajo.',
        nombre_empresa,
    ]
    try:
        send_mail(
            subject=f'Respuesta a su consulta: {consulta.asunto}',
            message='\n'.join(lineas),
            from_email=remitente,
            recipient_list=[destinatario],
        )
    except Exception:
        logger.exception('No se pudo enviar el correo de la consulta #%s', consulta.pk)
        return False
    return True
