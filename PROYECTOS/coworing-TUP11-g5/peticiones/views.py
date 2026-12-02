"""
Vistas de la aplicación peticiones.

Gestiona el Dashboard Administrativo (para Nivel 2 y Nivel 3), donde se listan
las peticiones pendientes con opciones para "Aceptar" o "Denegar", el historial
de resoluciones y el gestor de usuarios adaptado al nivel de permisos.
"""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from usuarios.decorators import requiere_nivel_administrador
from usuarios.forms import CreacionUsuarioJerarquicoForm
from usuarios.models import CustomUser
from .forms import ResolucionPeticionForm
from .models import Peticion


@requiere_nivel_administrador
def dashboard_administrativo(request):
    """
    Renderiza el Panel Administrativo (Dashboard de Gestión) para
    Administradores (Nivel 2) y Superadministradores (Nivel 3).

    Incluye:
    1. Lista de peticiones pendientes con acciones para "Aceptar" o "Denegar".
    2. Historial de peticiones evaluadas (Aceptadas y Denegadas).
    3. Gestor de usuarios correspondiente al nivel de permisos del operador:
       - Nivel 2 (Administrador): Crea y elimina Usuarios Comunes (Nivel 1).
         No puede crear, modificar ni eliminar usuarios de Nivel 3 ni Nivel 2.
       - Nivel 3 (Superadministrador): Crea y elimina tanto Administradores (Nivel 2)
         como Usuarios Comunes (Nivel 1).
    """
    peticiones_pendientes = Peticion.objects.filter(
        estado=Peticion.EstadoPeticion.PENDIENTE
    ).select_related('solicitante', 'espacio')

    peticiones_resueltas = Peticion.objects.exclude(
        estado=Peticion.EstadoPeticion.PENDIENTE
    ).select_related('solicitante', 'espacio', 'evaluado_por')[:20]

    # Listado completo de usuarios y marcación de cuáles puede gestionar el operador actual
    usuarios_sistema = CustomUser.objects.select_related('creado_por').all()
    usuarios_con_permiso = [
        {
            'instancia': u,
            'puede_eliminar': request.user.puede_gestionar_usuario(u),
        }
        for u in usuarios_sistema
    ]

    form_creacion_usuario = CreacionUsuarioJerarquicoForm(operador=request.user)

    metricas = {
        'total_pendientes': peticiones_pendientes.count(),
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
        'peticiones_resueltas': peticiones_resueltas,
        'usuarios_con_permiso': usuarios_con_permiso,
        'form_creacion_usuario': form_creacion_usuario,
        'metricas': metricas,
    }
    return render(request, 'peticiones/dashboard_admin.html', contexto)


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
        except ValidationError as exc:
            messages.error(request, f'Error de validación al resolver la petición: {exc}')
    else:
        messages.error(request, 'Los datos enviados para evaluar la petición no son válidos.')

    return redirect('peticiones:dashboard_admin')
