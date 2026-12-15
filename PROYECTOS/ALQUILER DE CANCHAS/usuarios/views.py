from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404 as obtener_o_404
from django.shortcuts import redirect as redirigir
from django.shortcuts import render as renderizar

from .forms import FormularioAltaUsuario, FormularioEdicionUsuario, FormularioRegistroCliente, FormularioMisDatos
from .models import Usuario
from core.auth import staff_required
from core.views import destino_seguro


def es_ultimo_staff_activo(usuario):
    return usuario.is_staff and usuario.is_active and not Usuario.objects.filter(
        is_staff=True, is_active=True
    ).exclude(pk=usuario.pk).exists()


@staff_required(login_url='/admin/login/')
def lista_usuarios(solicitud):
    usuarios = Usuario.objects.all()
    filtros = {
        'nombre': solicitud.GET.get('nombre', '').strip(),
        'email': solicitud.GET.get('email', '').strip(),
        'estado': solicitud.GET.get('estado', ''),
        'rol': solicitud.GET.get('rol', ''),
    }
    if filtros['nombre']:
        usuarios = usuarios.filter(
            Q(nombre__icontains=filtros['nombre']) | Q(apellido__icontains=filtros['nombre'])
        )
    if filtros['email']:
        usuarios = usuarios.filter(email__icontains=filtros['email'])
    if filtros['estado'] == 'activo':
        usuarios = usuarios.filter(is_active=True)
    elif filtros['estado'] == 'inactivo':
        usuarios = usuarios.filter(is_active=False)
    if filtros['rol'] == 'staff':
        usuarios = usuarios.filter(is_staff=True)
    elif filtros['rol'] == 'cliente':
        usuarios = usuarios.filter(is_staff=False)

    pagina = Paginator(usuarios.order_by('apellido', 'nombre'), 10).get_page(solicitud.GET.get('page'))
    return renderizar(solicitud, 'usuarios/lista_usuarios.html', {
        'usuarios': pagina,
        'page_obj': pagina,
        'filtros': filtros,
        'estadisticas': [
            {'etiqueta': 'Total de usuarios', 'valor': Usuario.objects.count(), 'clase': ''},
            {'etiqueta': 'Usuarios activos', 'valor': Usuario.objects.filter(is_active=True).count(), 'clase': 'enabled'},
            {'etiqueta': 'Usuarios inactivos', 'valor': Usuario.objects.filter(is_active=False).count(), 'clase': 'disabled'},
            {'etiqueta': 'Personal administrativo', 'valor': Usuario.objects.filter(is_staff=True).count(), 'clase': ''},
        ],
    })


@staff_required(login_url='/admin/login/')
def crear_usuario(solicitud):
    formulario = FormularioAltaUsuario(solicitud.POST or None)
    if solicitud.method == 'POST' and formulario.is_valid():
        formulario.save()
        return redirigir('usuarios:lista')
    return renderizar(solicitud, 'usuarios/formulario_usuario.html', {
        'formulario': formulario,
        'titulo': 'Nuevo usuario',
        'boton': 'Registrar usuario',
    })


@staff_required(login_url='/admin/login/')
def editar_usuario(solicitud, usuario_id):
    usuario = obtener_o_404(Usuario, pk=usuario_id)
    era_ultimo_staff_activo = es_ultimo_staff_activo(usuario)
    formulario = FormularioEdicionUsuario(solicitud.POST or None, instance=usuario)
    if solicitud.method == 'POST' and formulario.is_valid():
        if era_ultimo_staff_activo and not formulario.cleaned_data['is_active']:
            formulario.add_error(None, 'No se puede desactivar el último Staff activo.')
        else:
            formulario.save()
            return redirigir('usuarios:lista')
    return renderizar(solicitud, 'usuarios/formulario_usuario.html', {
        'formulario': formulario,
        'titulo': 'Editar usuario',
        'boton': 'Guardar cambios',
        'usuario': usuario,
    })


@staff_required(login_url='/admin/login/')
def eliminar_usuario(solicitud, usuario_id):
    usuario = obtener_o_404(Usuario, pk=usuario_id)
    if solicitud.method == 'POST':
        if es_ultimo_staff_activo(usuario):
            messages.error(solicitud, 'No se puede eliminar el último Staff activo.')
            return redirigir('usuarios:lista')
        usuario.delete()
        return redirigir('usuarios:lista')
    return renderizar(solicitud, 'usuarios/confirmar_eliminacion.html', {'usuario': usuario})


def registrar_cliente(solicitud):
    if solicitud.user.is_authenticated:
        return redirigir(destino_seguro(solicitud, 'reservas:disponibilidad'))

    formulario = FormularioRegistroCliente(solicitud.POST or None)
    if solicitud.method == 'POST' and formulario.is_valid():
        usuario = formulario.save()
        login(solicitud, usuario)
        messages.success(solicitud, f'¡Bienvenida/o, {usuario.nombre}! Ya podés reservar tu cancha.')
        return redirigir(destino_seguro(solicitud, 'reservas:disponibilidad'))

    return renderizar(solicitud, 'usuarios/registro.html', {
        'formulario': formulario,
        'next': solicitud.POST.get('next') or solicitud.GET.get('next', ''),
    })


@login_required(login_url='/ingresar/')
def mis_datos(solicitud):
    formulario = FormularioMisDatos(solicitud.POST or None, instance=solicitud.user)
    if solicitud.method == 'POST' and formulario.is_valid():
        formulario.save()
        messages.success(solicitud, 'Tus datos fueron actualizados correctamente.')
        return redirigir('usuarios:mis_datos')
    return renderizar(solicitud, 'usuarios/mis_datos.html', {'formulario': formulario})


@login_required(login_url='/ingresar/')
def cambiar_contrasena(solicitud):
    formulario = PasswordChangeForm(solicitud.user, solicitud.POST or None)
    if solicitud.method == 'POST' and formulario.is_valid():
        usuario = formulario.save()
        update_session_auth_hash(solicitud, usuario)
        messages.success(solicitud, 'La contraseña fue actualizada correctamente.')
        return redirigir('usuarios:cambiar_contrasena')
    return renderizar(solicitud, 'usuarios/cambiar_contrasena.html', {'formulario': formulario})
