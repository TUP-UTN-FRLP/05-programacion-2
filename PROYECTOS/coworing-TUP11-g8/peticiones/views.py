"""
Vistas de la aplicación peticiones.

Gestiona el Dashboard Administrativo (para Nivel 2 y Nivel 3), donde se listan
las peticiones pendientes con opciones para "Aceptar" o "Denegar", el historial
de resoluciones y el gestor de usuarios adaptado al nivel de permisos.
"""

from urllib.parse import urlencode
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods
from espacios.models import EspacioTrabajo
from usuarios.decorators import (
    requiere_nivel_administrador,
    requiere_nivel_superadministrador,
)
from usuarios.forms import CreacionUsuarioJerarquicoForm
from usuarios.models import CustomUser
from .emails import enviar_correo_cancelacion_peticion
from .forms import (
    BusquedaEspaciosForm,
    FiltroPeticionesForm,
    ReservaAdministrativaForm,
    ReservaEspacioForm,
    ResolucionPeticionForm,
    RespuestaConsultaForm,
)
from .models import Peticion
from .notificaciones import enviar_confirmacion_reserva, enviar_respuesta_consulta


PETICIONES_POR_PAGINA = 10
USUARIOS_POR_PAGINA = 10


def _texto_error(exc):
    """Convierte una ValidationError en un texto legible para mensajes."""
    return ' '.join(exc.messages)


def _avisar_correo(request, peticion):
    """Envía la confirmación de una reserva aceptada e informa si el correo falló."""
    if peticion.es_reserva_con_horario and not enviar_confirmacion_reserva(peticion):
        messages.warning(
            request,
            f'La reserva #{peticion.pk} quedó aceptada, pero no se pudo enviar el correo '
            f'de confirmación a {peticion.solicitante.email}.',
        )


def _programar_correo_peticion(peticion_id, funcion_envio):
    """Programa el envío del correo una vez confirmada la transacción en BD."""
    transaction.on_commit(
        lambda: funcion_envio(
            Peticion.objects.select_related('solicitante', 'espacio', 'evaluado_por').get(
                pk=peticion_id
            )
        )
    )


def _contexto_dashboard(request):
    pendientes = Peticion.objects.filter(
        estado=Peticion.EstadoPeticion.PENDIENTE
    ).select_related('solicitante', 'espacio')
    peticiones_pendientes = pendientes.filter(tipo=Peticion.TipoPeticion.RESERVA_ESPACIO)
    consultas_pendientes = pendientes.filter(
        tipo=Peticion.TipoPeticion.CONSULTA_GENERAL
    ).order_by('fecha_creacion')

    # Registro completo de peticiones con filtros y paginación
    form_filtros = FiltroPeticionesForm(request.GET or None)
    registro = form_filtros.filtrar(
        Peticion.objects.select_related('solicitante', 'espacio', 'evaluado_por')
    )
    pagina_registro = Paginator(registro, PETICIONES_POR_PAGINA).get_page(
        request.GET.get('pagina')
    )

    # Padrón de usuarios con búsqueda, paginación y permisos del operador actual
    busqueda_usuario = request.GET.get('q_usuario', '').strip()
    usuarios_sistema = CustomUser.objects.select_related('creado_por')
    if busqueda_usuario:
        usuarios_sistema = usuarios_sistema.filter(
            Q(first_name__icontains=busqueda_usuario)
            | Q(last_name__icontains=busqueda_usuario)
            | Q(username__icontains=busqueda_usuario)
            | Q(email__icontains=busqueda_usuario)
            | Q(dni__icontains=busqueda_usuario)
        )
    pagina_usuarios = Paginator(usuarios_sistema, USUARIOS_POR_PAGINA).get_page(
        request.GET.get('pagina_usuarios')
    )
    usuarios_con_permiso = [
        {
            'instancia': u,
            'puede_eliminar': request.user.puede_gestionar_usuario(u),
        }
        for u in pagina_usuarios
    ]

    form_creacion_usuario = CreacionUsuarioJerarquicoForm(operador=request.user)

    metricas = {
        'total_pendientes': peticiones_pendientes.count(),
        'total_consultas_pendientes': consultas_pendientes.count(),
        'total_aceptadas': Peticion.objects.filter(estado=Peticion.EstadoPeticion.ACEPTADA).count(),
        'total_denegadas': Peticion.objects.filter(estado=Peticion.EstadoPeticion.DENEGADA).count(),
        'total_usuarios_comunes': CustomUser.objects.filter(
            nivel_jerarquia=CustomUser.NivelJerarquia.NIVEL_1_COMUN
        ).count(),
        'total_administradores': CustomUser.objects.filter(
            nivel_jerarquia=CustomUser.NivelJerarquia.NIVEL_2_ADMIN
        ).count(),
        'total_superadmins': CustomUser.objects.filter(
            nivel_jerarquia=CustomUser.NivelJerarquia.NIVEL_3_SUPERADMIN
        ).count(),
    }

    contexto = {
        'peticiones_pendientes': peticiones_pendientes,
        'consultas_pendientes': consultas_pendientes,
        'form_filtros': form_filtros,
        'pagina_registro': pagina_registro,
        'busqueda_usuario': busqueda_usuario,
        'pagina_usuarios': pagina_usuarios,
        'usuarios_con_permiso': usuarios_con_permiso,
        'form_creacion_usuario': form_creacion_usuario,
        'form_reserva_administrativa': ReservaAdministrativaForm(),
        'metricas': metricas,
    }

    return contexto


@requiere_nivel_administrador
def dashboard_administrativo(request):
    """Renderiza el panel operativo del Administrador."""
    contexto = _contexto_dashboard(request)
    return render(request, 'peticiones/dashboard_admin.html', contexto)


@requiere_nivel_superadministrador
def dashboard_superadministrativo(request):
    """Renderiza el panel propio del Superadministrador."""
    contexto = _contexto_dashboard(request)
    return render(request, 'peticiones/dashboard_superadmin.html', contexto)


@require_http_methods(['GET'])
def buscar_espacios(request):
    """
    Primer paso de la reserva (regla 6 de cátedra): se ingresan fecha, horario y
    cantidad de personas, y se listan solo los espacios disponibles que cumplen
    capacidad y no están reservados en esa franja.
    """
    form = BusquedaEspaciosForm(request.GET or None)
    resultados = None
    parametros_reserva = ''
    if form.is_bound and form.is_valid():
        resultados = form.buscar()
        datos = form.cleaned_data
        parametros_reserva = urlencode({
            'fecha_solicitada': datos['fecha_solicitada'].isoformat(),
            'hora_inicio': datos['hora_inicio'].strftime('%H:%M'),
            'horas': datos['horas'],
            'cantidad_personas': datos['cantidad_personas'],
        })

    usuario = request.user
    return render(request, 'peticiones/buscar_espacios.html', {
        'form': form,
        'resultados': resultados,
        'parametros_reserva': parametros_reserva,
        'puede_reservar': not usuario.is_authenticated or usuario.es_usuario_comun,
    })


@login_required(login_url='usuarios:acceso_usuario')
@require_http_methods(['GET', 'POST'])
def solicitar_reserva(request, espacio_id):
    """Registra como pendiente la solicitud de alquiler de un espacio."""
    espacio = get_object_or_404(EspacioTrabajo, pk=espacio_id, disponible=True)
    if not request.user.es_usuario_comun:
        messages.warning(
            request,
            'Los alquileres deben solicitarse desde una cuenta de Usuario.',
        )
        return redirect('usuarios:redireccion_post_login')

    inicial = {
        campo: request.GET[campo]
        for campo in ('fecha_solicitada', 'hora_inicio', 'horas', 'cantidad_personas')
        if request.GET.get(campo)
    }
    form = ReservaEspacioForm(request.POST or None, espacio=espacio, initial=inicial)
    if request.method == 'POST' and form.is_valid():
        datos = form.cleaned_data
        peticion = Peticion(
            solicitante=request.user,
            espacio=espacio,
            tipo=Peticion.TipoPeticion.RESERVA_ESPACIO,
            asunto=f'Reserva {espacio.codigo}',
            fecha_solicitada=datos['fecha_solicitada'],
            hora_inicio=datos['hora_inicio'],
            horas=datos['horas'],
            cantidad_personas=datos['cantidad_personas'],
            descripcion=datos['descripcion'],
        )
        try:
            peticion.save()
        except ValidationError as exc:
            form.add_error(None, exc.messages)
        else:
            messages.success(
                request,
                f'La solicitud de alquiler de {espacio.nombre} fue enviada y espera '
                'la aprobación de la administración.',
            )
            return redirect('usuarios:panel_usuario')

    return render(request, 'peticiones/reservar_espacio.html', {
        'espacio': espacio,
        'form': form,
    })


@login_required(login_url='usuarios:acceso_usuario')
@require_http_methods(['GET', 'POST'])
def editar_reserva(request, peticion_id):
    """Permite al Usuario modificar una reserva propia que sigue pendiente."""
    peticion = get_object_or_404(
        Peticion.objects.select_related('espacio'),
        pk=peticion_id,
        solicitante=request.user,
    )
    if not peticion.puede_editarse:
        messages.error(
            request,
            'Solo pueden modificarse reservas de espacio que siguen pendientes de revisión.',
        )
        return redirect('usuarios:panel_usuario')

    espacio = peticion.espacio
    inicial = {campo: getattr(peticion, campo) for campo in Peticion.CAMPOS_EDITABLES_RESERVA}
    form = ReservaEspacioForm(request.POST or None, espacio=espacio, initial=inicial)
    if request.method == 'POST' and form.is_valid():
        try:
            peticion.editar(request.user, **form.cleaned_data)
        except ValidationError as exc:
            if hasattr(exc, 'error_dict'):
                for campo, errores in exc.message_dict.items():
                    form.add_error(campo if campo in form.fields else None, errores)
            else:
                form.add_error(None, exc.messages)
        else:
            messages.success(
                request,
                f'La reserva #{peticion.pk} de {espacio.nombre} fue modificada y sigue '
                'pendiente de aprobación.',
            )
            return redirect('usuarios:panel_usuario')

    return render(request, 'peticiones/reservar_espacio.html', {
        'espacio': espacio,
        'form': form,
        'peticion': peticion,
    })


@requiere_nivel_administrador
@require_http_methods(['POST'])
def crear_reserva_administrativa(request):
    """Crea y confirma una reserva a nombre de un usuario común."""
    form = ReservaAdministrativaForm(request.POST)
    if form.is_valid():
        datos = form.cleaned_data
        espacio = datos['espacio']
        peticion = Peticion(
            solicitante=datos['solicitante'],
            espacio=espacio,
            tipo=Peticion.TipoPeticion.RESERVA_ESPACIO,
            asunto=f'Reserva {espacio.codigo}',
            fecha_solicitada=datos['fecha_solicitada'],
            hora_inicio=datos['hora_inicio'],
            horas=datos['horas'],
            cantidad_personas=datos['cantidad_personas'],
            descripcion=datos['descripcion'],
        )
        try:
            peticion.resolver(
                operador_staff=request.user,
                nuevo_estado=Peticion.EstadoPeticion.ACEPTADA,
                observacion='Reserva confirmada por Administración.',
            )
        except ValidationError as exc:
            messages.error(request, f'No se pudo confirmar la reserva: {_texto_error(exc)}')
        else:
            messages.success(
                request,
                f'Reserva confirmada para {datos["solicitante"].get_full_name()} '
                f'en {espacio.nombre}.',
            )
            _avisar_correo(request, peticion)
    else:
        for campo, errores in form.errors.items():
            etiqueta = form.fields[campo].label if campo in form.fields else 'Formulario'
            for error in errores:
                messages.error(request, f'{etiqueta}: {error}')

    return redirect('usuarios:redireccion_post_login')


@requiere_nivel_administrador
@require_http_methods(['POST'])
def procesar_peticion(request, peticion_id):
    """
    Procesa la acción de "Aceptar" o "Denegar" sobre una petición pendiente.

    Verifica en el servidor que el operador tenga Nivel 2 o Nivel 3 y ejecuta
    el método de dominio `peticion.resolver(...)` que invoca `full_clean()`.
    """
    peticion = get_object_or_404(Peticion, pk=peticion_id)

    form = ResolucionPeticionForm(request.POST)
    if form.is_valid():
        decision = form.cleaned_data['decision']
        observacion = form.cleaned_data['observacion_resolucion']
        try:
            peticion.resolver(
                operador_staff=request.user,
                nuevo_estado=decision,
                observacion=observacion,
            )
            etiqueta = 'ACEPTADA' if decision == Peticion.EstadoPeticion.ACEPTADA else 'DENEGADA'
            messages.success(
                request,
                f'La petición #{peticion.pk} ("{peticion.asunto}") de '
                f'{peticion.solicitante.get_full_name()} fue {etiqueta} correctamente.'
            )
            if decision == Peticion.EstadoPeticion.ACEPTADA:
                _avisar_correo(request, peticion)
        except ValidationError as exc:
            messages.error(request, f'No se pudo resolver la petición: {_texto_error(exc)}')
    else:
        messages.error(request, 'Los datos enviados para evaluar la petición no son válidos.')

    return redirect('usuarios:redireccion_post_login')


@requiere_nivel_administrador
@require_http_methods(['POST'])
def responder_consulta(request, peticion_id):
    """Registra la respuesta del Staff a una consulta pendiente y avisa al usuario."""
    consulta = get_object_or_404(
        Peticion.objects.select_related('solicitante'),
        pk=peticion_id,
        tipo=Peticion.TipoPeticion.CONSULTA_GENERAL,
    )
    form = RespuestaConsultaForm(request.POST)
    if form.is_valid():
        try:
            consulta.responder(request.user, form.cleaned_data['respuesta'])
        except ValidationError as exc:
            messages.error(request, f'No se pudo responder la consulta: {_texto_error(exc)}')
        else:
            messages.success(
                request,
                f'La consulta #{consulta.pk} de {consulta.solicitante.get_full_name()} fue respondida.',
            )
            if not enviar_respuesta_consulta(consulta):
                messages.warning(
                    request,
                    'La respuesta quedó guardada, pero no se pudo enviar el aviso por correo.',
                )
    else:
        for error in form.errors.get('respuesta', []):
            messages.error(request, f'Respuesta: {error}')

    return redirect(f"{reverse('usuarios:redireccion_post_login')}#bandeja-consultas")


@login_required(login_url='usuarios:acceso_usuario')
@require_http_methods(['POST'])
def cancelar_peticion(request, peticion_id):
    """Permite al Usuario retirar una petición propia que sigue pendiente."""
    peticion = get_object_or_404(Peticion, pk=peticion_id, solicitante=request.user)
    try:
        peticion.cancelar(request.user)
    except ValidationError as exc:
        messages.error(request, _texto_error(exc))
    else:
        _programar_correo_peticion(peticion.pk, enviar_correo_cancelacion_peticion)
        messages.success(request, f'La petición #{peticion.pk} fue cancelada.')
    return redirect('usuarios:panel_usuario') 