"""
Vistas de la aplicación usuarios.

Gestiona:
- Pantalla de Acceso para Usuario (inicio de sesión) con enlace a "¿Sos administrador?"
  y acceso a la vista independiente de registro.
- Vista independiente de Registro de Usuario (creación de perfil Nivel 1 en backend).
- Pantalla de Acceso exclusiva para Administradores y Superadministradores (validación
  extendida de DNI, legajo administrativo y código de seguridad de staff).
- Redirecciones automáticas según jerarquía numérica de backend.
- Espacio de trabajo del Usuario (formulario de peticiones y seguimiento).
- Alta y eliminación jerárquica de usuarios desde el Espacio de trabajo administrativo.
"""

from django.contrib import messages
from django.contrib.auth import login, logout
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from peticiones.forms import PeticionUsuarioForm
from peticiones.models import Peticion
from .decorators import requiere_nivel_administrador, requiere_usuario_autenticado
from .forms import (
    CreacionUsuarioJerarquicoForm,
    LoginAdministradorForm,
    LoginUsuarioComunForm,
    RegistroUsuarioComunForm,
)
from .models import CustomUser


def _obtener_etiqueta_rol(usuario):
    """Retorna la denominación pública del rol sin exponer niveles numéricos en la UI."""
    if usuario.es_superadministrador:
        return 'Superadministrador'
    if usuario.es_administrador:
        return 'Administrador'
    return 'Usuario'


def redireccion_post_login(request):
    """
    Redirige al usuario autenticado al espacio de trabajo correspondiente a su nivel:
    - Nivel 1 -> Espacio de trabajo de Usuario (`usuarios:panel_usuario`).
    - Nivel 2 y Nivel 3 -> Espacio de trabajo administrativo (`peticiones:dashboard_admin`).
    """
    if not request.user.is_authenticated:
        return redirect('usuarios:acceso_usuario')

    if request.user.tiene_acceso_administrativo:
        return redirect('peticiones:dashboard_admin')

    return redirect('usuarios:panel_usuario')


@require_http_methods(['GET', 'POST'])
def acceso_usuario(request):
    """
    Vista exclusiva de inicio de sesión para Usuario (Nivel 1 en backend).

    Se accede desde el botón "Acceso" de la barra de navegación o desde la Landing Page.
    """
    if request.user.is_authenticated:
        return redireccion_post_login(request)

    if request.method == 'POST':
        login_form = LoginUsuarioComunForm(request=request, data=request.POST)
        if login_form.is_valid():
            usuario = login_form.get_user()
            if usuario.tiene_acceso_administrativo:
                messages.info(
                    request,
                    'Se detectó una cuenta administrativa. Por seguridad, utilice '
                    'el formulario extendido de Administradores con su legajo y clave de staff.'
                )
                return redirect('usuarios:acceso_admin')

            login(request, usuario)
            messages.success(
                request,
                f'Sesión iniciada correctamente. Bienvenido/a, {usuario.get_full_name()}.'
            )
            return redirect('usuarios:panel_usuario')
        messages.error(
            request,
            'No fue posible iniciar sesión. Verifique su usuario y contraseña.'
        )
    else:
        login_form = LoginUsuarioComunForm(request=request)

    return render(request, 'usuarios/acceso_usuario.html', {'login_form': login_form})


@require_http_methods(['GET', 'POST'])
def registro_usuario(request):
    """
    Vista independiente para la creación de una cuenta de Usuario (Nivel 1 en backend).

    Renderiza el template exclusivo `usuarios/registro_usuario.html`.
    """
    if request.user.is_authenticated:
        return redireccion_post_login(request)

    if request.method == 'POST':
        form = RegistroUsuarioComunForm(request.POST)
        if form.is_valid():
            nuevo_usuario = form.save()
            login(request, nuevo_usuario)
            messages.success(
                request,
                f'¡Bienvenido/a {nuevo_usuario.get_full_name()}! Su perfil de '
                f'Usuario fue creado con éxito.'
            )
            return redirect('usuarios:panel_usuario')
        messages.error(
            request,
            'Por favor corrija los errores señalados en el formulario de registro.'
        )
    else:
        form = RegistroUsuarioComunForm()

    return render(request, 'usuarios/registro_usuario.html', {'form': form})


@require_http_methods(['GET', 'POST'])
def acceso_administrador(request):
    """
    Vista de autenticación especial para Administradores (Nivel 2) y
    Superadministradores (Nivel 3).

    Exige usuario, contraseña, DNI, legajo administrativo (`ADM-XXXX` / `SUP-XXXX`),
    código de seguridad de staff y rol asignado, redirigiendo al Espacio de trabajo.
    """
    if request.user.is_authenticated and request.user.tiene_acceso_administrativo:
        return redirect('peticiones:dashboard_admin')

    if request.method == 'POST':
        form = LoginAdministradorForm(request=request, data=request.POST)
        if form.is_valid():
            usuario_staff = form.get_user()
            login(request, usuario_staff)
            rol_staff = _obtener_etiqueta_rol(usuario_staff)
            messages.success(
                request,
                f'Acceso administrativo verificado: {usuario_staff.get_full_name()} '
                f'[{rol_staff} - Legajo {usuario_staff.legajo_staff}].'
            )
            return redirect('peticiones:dashboard_admin')
        messages.error(
            request,
            'Validación administrativa rechazada. Verifique sus credenciales.'
        )
    else:
        form = LoginAdministradorForm(request=request)

    return render(request, 'usuarios/acceso_admin.html', {'form': form})


@requiere_usuario_autenticado
@require_http_methods(['GET', 'POST'])
def panel_usuario(request):
    """
    Espacio de trabajo del Usuario (Nivel 1 en backend).

    Permite completar el formulario para generar una petición o consulta y
    visualizar el estado de sus propias solicitudes enviadas.
    """
    if request.user.tiene_acceso_administrativo:
        return redirect('peticiones:dashboard_admin')

    if request.method == 'POST':
        form_peticion = PeticionUsuarioForm(request.POST)
        if form_peticion.is_valid():
            nueva_peticion = form_peticion.save(commit=False)
            nueva_peticion.solicitante = request.user
            nueva_peticion.save()
            messages.success(
                request,
                f'Su petición "{nueva_peticion.asunto}" fue registrada correctamente '
                f'y se encuentra PENDIENTE de evaluación administrativa.'
            )
            return redirect('usuarios:panel_usuario')
        messages.error(
            request,
            'Revise los campos del formulario antes de enviar su petición.'
        )
    else:
        form_peticion = PeticionUsuarioForm()

    mis_peticiones = Peticion.objects.filter(
        solicitante=request.user
    ).select_related('espacio', 'evaluado_por')

    contexto = {
        'form_peticion': form_peticion,
        'mis_peticiones': mis_peticiones,
    }
    return render(request, 'usuarios/panel_usuario.html', contexto)


@requiere_nivel_administrador
@require_http_methods(['POST'])
def crear_usuario_jerarquico(request):
    """
    Procesa el alta de un nuevo usuario desde el Espacio de trabajo administrativo:
    - Nivel 2 (Administrador): Solo puede crear Usuarios (Nivel 1).
    - Nivel 3 (Superadministrador): Puede crear Administradores (Nivel 2) y
      Usuarios (Nivel 1).
    """
    form = CreacionUsuarioJerarquicoForm(operador=request.user, data=request.POST)
    if form.is_valid():
        usuario_creado = form.save()
        rol_creado = _obtener_etiqueta_rol(usuario_creado)
        messages.success(
            request,
            f'Usuario "{usuario_creado.username}" ({rol_creado}) '
            f'creado exitosamente por {request.user.username}.'
        )
    else:
        for campo, errores in form.errors.items():
            for error in errores:
                messages.error(request, f'Error en alta de usuario ({campo}): {error}')

    return redirect('peticiones:dashboard_admin')


@requiere_nivel_administrador
@require_http_methods(['GET', 'POST'])
def eliminar_usuario_jerarquico(request, usuario_id):
    """
    Gestiona la eliminación de un usuario respetando estrictamente la jerarquía:
    - Nivel 2 (Administrador): Solo puede eliminar Usuarios (Nivel 1).
    - Nivel 3 (Superadministrador): Puede eliminar Administradores (Nivel 2)
      y Usuarios (Nivel 1).
    """
    usuario_objetivo = get_object_or_404(CustomUser, pk=usuario_id)

    if not request.user.puede_gestionar_usuario(usuario_objetivo):
        messages.error(
            request,
            f'Violación de jerarquía bloqueada: Su rol ({_obtener_etiqueta_rol(request.user)}) '
            f'no posee permisos para eliminar a "{usuario_objetivo.username}" '
            f'({_obtener_etiqueta_rol(usuario_objetivo)}).'
        )
        return redirect('peticiones:dashboard_admin')

    if request.method == 'POST':
        nombre_eliminado = f'{usuario_objetivo.get_full_name()} ({usuario_objetivo.username})'
        rol_eliminado = _obtener_etiqueta_rol(usuario_objetivo)
        try:
            if usuario_objetivo.es_usuario_comun:
                usuario_objetivo.peticiones_realizadas.all().delete()
            usuario_objetivo.delete()
            messages.success(
                request,
                f'El usuario {nombre_eliminado} [{rol_eliminado}] fue eliminado correctamente.'
            )
        except ProtectedError:
            messages.error(
                request,
                f'No es posible eliminar físicamente a {nombre_eliminado} porque posee '
                f'registros históricos protegidos (on_delete=PROTECT) como evaluador o creador.'
            )
        return redirect('peticiones:dashboard_admin')

    contexto = {
        'usuario_objetivo': usuario_objetivo,
    }
    return render(request, 'usuarios/confirmar_eliminar_usuario.html', contexto)


@require_http_methods(['POST', 'GET'])
def cerrar_sesion(request):
    """Cierra la sesión activa del usuario y redirige a la Landing Page pública."""
    if request.user.is_authenticated:
        logout(request)
        messages.info(request, 'Ha cerrado su sesión en el sistema de coworking.')
    return redirect('base:landing')
