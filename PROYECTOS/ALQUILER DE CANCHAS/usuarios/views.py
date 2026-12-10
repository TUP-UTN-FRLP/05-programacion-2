from django.contrib import messages
from django.contrib.auth import login
from django.shortcuts import get_object_or_404 as obtener_o_404
from django.shortcuts import redirect as redirigir
from django.shortcuts import render as renderizar

from .forms import FormularioAltaUsuario, FormularioEdicionUsuario, FormularioRegistroCliente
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
    return renderizar(solicitud, 'usuarios/lista_usuarios.html', {
        'usuarios': usuarios,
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
        return redirigir(destino_seguro(solicitud, 'reservas:crear'))

    formulario = FormularioRegistroCliente(solicitud.POST or None)
    if solicitud.method == 'POST' and formulario.is_valid():
        usuario = formulario.save()
        login(solicitud, usuario)
        messages.success(solicitud, f'¡Bienvenida/o, {usuario.nombre}! Ya podés reservar tu cancha.')
        return redirigir(destino_seguro(solicitud, 'reservas:crear'))

    return renderizar(solicitud, 'usuarios/registro.html', {
        'formulario': formulario,
        'next': solicitud.POST.get('next') or solicitud.GET.get('next', ''),
    })
