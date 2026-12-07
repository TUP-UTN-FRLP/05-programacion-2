"""
Vistas de la aplicación usuarios.

Gestiona:
- Inicio de sesión único por correo con redirección según el nivel de usuario.
- Vista independiente de Registro de Usuario (creación de perfil Nivel 1 en backend).
- Redirecciones automáticas a los paneles de Usuario, Administrador y Superadministrador.
- Espacio de trabajo del Usuario (formulario de peticiones y seguimiento).
- Alta y eliminación jerárquica de usuarios desde el Espacio de trabajo administrativo.
"""

from django.contrib import messages
from django.contrib.auth import login, logout
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods
from peticiones.forms import ConsultaUsuarioForm
from peticiones.models import Peticion
from .decorators import requiere_nivel_administrador, requiere_usuario_autenticado
from .forms import (
    CreacionUsuarioJerarquicoForm,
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
    - Nivel 2 -> Panel de Administrador (`peticiones:dashboard_admin`).
    - Nivel 3 -> Panel de Superadministrador (`peticiones:dashboard_superadmin`).
    """
    if not request.user.is_authenticated:
        return redirect('usuarios:acceso_usuario')

    if request.user.es_superadministrador:
        return redirect('peticiones:dashboard_superadmin')

    if request.user.es_administrador:
        return redirect('peticiones:dashboard_admin')

    return redirect('usuarios:panel_usuario')


def _redireccionar_despues_de_autenticar(request):
    """Vuelve a una ruta local solicitada o deriva al panel propio del rol."""
    destino = request.POST.get('next') or request.GET.get('next')
    if destino and url_has_allowed_host_and_scheme(
        destino,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(destino)
    return redireccion_post_login(request)


@require_http_methods(['GET', 'POST'])
def acceso_usuario(request):
    """
    Inicio de sesión único por correo para los tres niveles de usuario.
    """
    if request.user.is_authenticated:
        return _redireccionar_despues_de_autenticar(request)

    if request.method == 'POST':
        login_form = LoginUsuarioComunForm(request=request, data=request.POST)
        if login_form.is_valid():
            usuario = login_form.get_user()
            login(request, usuario)
            messages.success(
                request,
                f'Sesión iniciada correctamente. Bienvenido/a, {usuario.get_full_name()}.'
            )
            return _redireccionar_despues_de_autenticar(request)
        messages.error(
            request,
            'No fue posible iniciar sesión. Verifique su correo y contraseña.'
        )
    else:
        login_form = LoginUsuarioComunForm(request=request)

    return render(request, 'usuarios/acceso_usuario.html', {
        'login_form': login_form,
        'next': request.GET.get('next') or request.POST.get('next', ''),
    })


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
            return _redireccionar_despues_de_autenticar(request)
        messages.error(
            request,
            'Por favor corrija los errores señalados en el formulario de registro.'
        )
    else:
        form = RegistroUsuarioComunForm()

    return render(request, 'usuarios/registro_usuario.html', {
        'form': form,
        'next': request.GET.get('next') or request.POST.get('next', ''),
    })


@requiere_usuario_autenticado
@require_http_methods(['GET', 'POST'])
def panel_usuario(request):
    """
    Espacio de trabajo del Usuario (Nivel 1 en backend).

    Permite completar el formulario para generar una petición o consulta y
    visualizar el estado de sus propias solicitudes enviadas.
    """
    if request.user.tiene_acceso_administrativo:
        return redireccion_post_login(request)

    if request.method == 'POST':
        form_consulta = ConsultaUsuarioForm(request.POST)
        form_consulta.instance.solicitante = request.user
        if form_consulta.is_valid():
            nueva_consulta = form_consulta.save()
            messages.success(
                request,
                f'Su consulta "{nueva_consulta.asunto}" fue enviada a la administración.'
            )
            return redirect('usuarios:panel_usuario')
        messages.error(
            request,
            'Revise los campos del formulario antes de enviar su consulta.'
        )
    else:
        form_consulta = ConsultaUsuarioForm()

    mis_peticiones = Peticion.objects.filter(
        solicitante=request.user
    ).select_related('espacio', 'evaluado_por')

    contexto = {
        'form_consulta': form_consulta,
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
            etiqueta = str(form.fields[campo].label) if campo in form.fields else 'Alta de usuario'
            etiqueta = etiqueta[:1].upper() + etiqueta[1:]
            for error in errores:
                messages.error(request, f'{etiqueta}: {error}')

    return redireccion_post_login(request)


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
        return redireccion_post_login(request)

    # Se borra físicamente solo a un Usuario sin historial; al resto se lo da de baja
    conservar = usuario_objetivo.es_administrador or usuario_objetivo.tiene_historial

    if request.method == 'POST':
        nombre = f'{usuario_objetivo.get_full_name()} ({usuario_objetivo.username})'
        rol = _obtener_etiqueta_rol(usuario_objetivo)
        if conservar:
            canceladas = usuario_objetivo.dar_de_baja()
            detalle = (
                f' Se cancelaron {canceladas} solicitud(es) pendiente(s).' if canceladas else ''
            )
            messages.success(
                request,
                f'La cuenta de {nombre} [{rol}] fue dada de baja y se conservó su historial.'
                f'{detalle} Puede reactivarla desde el gestor de usuarios.'
            )
        else:
            try:
                usuario_objetivo.delete()
            except ProtectedError:
                messages.error(
                    request,
                    f'No es posible eliminar a {nombre} porque posee registros históricos.',
                )
            else:
                messages.success(request, f'El usuario {nombre} [{rol}] fue eliminado.')
        return redireccion_post_login(request)

    contexto = {
        'usuario_objetivo': usuario_objetivo,
        'accion': 'desactivar' if conservar else 'eliminar',
    }
    return render(request, 'usuarios/confirmar_eliminar_usuario.html', contexto)


@requiere_nivel_administrador
@require_http_methods(['POST'])
def reactivar_usuario(request, usuario_id):
    """Vuelve a habilitar una cuenta dada de baja, respetando la jerarquía."""
    usuario_objetivo = get_object_or_404(CustomUser, pk=usuario_id, is_active=False)
    if not request.user.puede_gestionar_usuario(usuario_objetivo):
        messages.error(
            request,
            f'Su rol ({_obtener_etiqueta_rol(request.user)}) no puede reactivar a '
            f'"{usuario_objetivo.username}" ({_obtener_etiqueta_rol(usuario_objetivo)}).'
        )
    else:
        usuario_objetivo.reactivar()
        messages.success(
            request,
            f'La cuenta de {usuario_objetivo.get_full_name()} ({usuario_objetivo.username}) '
            'fue reactivada.'
        )
    return redirect(f"{reverse('usuarios:redireccion_post_login')}#buscar-usuarios")


@require_http_methods(['POST'])
def cerrar_sesion(request):
    """
    Cierra la sesión activa del usuario y redirige a la Landing Page pública.

    Solo acepta POST (con token CSRF) para que un enlace externo no pueda
    cerrar la sesión del usuario sin su intención.
    """
    if request.user.is_authenticated:
        logout(request)
        messages.info(request, 'Ha cerrado su sesión en el sistema de coworking.')
    return redirect('base:landing')
