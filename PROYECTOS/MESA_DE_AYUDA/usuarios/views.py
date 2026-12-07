from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, ProtectedError
from django.shortcuts import get_object_or_404, redirect, render

from mesaayuda.formularios import sin_acentos
from mesaayuda.permisos import solo_internos

from . import servicios
from .forms import RolForm, UsuarioForm
from .models import Rol, Usuario


def _pasar_errores(form, error):
    """Lleva un ValidationError del servicio al formulario."""
    if hasattr(error, "error_dict"):
        for campo, errores in error.error_dict.items():
            form.add_error(campo if campo in form.fields else None, errores)
    else:
        form.add_error(None, error)


@solo_internos
def listado(request):
    usuarios = Usuario.objects.select_related("rol")
    return render(request, "usuarios/listado.html", {"usuarios": usuarios})


@solo_internos
def detalle(request, pk):
    usuario = get_object_or_404(Usuario, pk=pk)
    return render(request, "usuarios/detalle.html", {"usuario": usuario})


@solo_internos
def alta(request):
    if request.method == "POST":
        form = UsuarioForm(request.POST)
        if form.is_valid():
            datos = form.cleaned_data
            try:
                usuario = servicios.crear_usuario(
                    nombre=datos["nombre"], legajo=datos["legajo"], email=datos["email"],
                    rol=datos["rol"], clave=datos["clave1"],
                )
            except ValidationError as error:
                _pasar_errores(form, error)
            else:
                messages.success(request, f"Se dio de alta: {usuario}. Ya puede ingresar con su legajo y clave.")
                return redirect(usuario)
    else:
        form = UsuarioForm()
    return render(request, "usuarios/form.html", {"form": form, "titulo": "Nuevo usuario"})


@solo_internos
def editar(request, pk):
    usuario = get_object_or_404(Usuario, pk=pk)
    if request.method == "POST":
        form = UsuarioForm(request.POST, instance=usuario)
        if form.is_valid():
            try:
                servicios.actualizar_usuario(form.instance, clave=form.cleaned_data["clave1"] or None)
            except ValidationError as error:
                _pasar_errores(form, error)
            else:
                messages.success(request, f"Se modificó: {usuario}.")
                return redirect(usuario)
    else:
        form = UsuarioForm(instance=usuario)
    return render(request, "usuarios/form.html", {"form": form, "titulo": f"Editar {usuario}"})


@solo_internos
def baja(request, pk):
    usuario = get_object_or_404(Usuario, pk=pk)
    if request.method == "POST":
        try:
            servicios.eliminar_usuario(usuario, por=request.perfil)
        except ValidationError as error:
            messages.error(request, error.messages[0])
            return redirect(usuario)
        except ProtectedError:
            messages.error(request, "No se puede eliminar porque tiene tickets o comentarios asociados.")
            return redirect(usuario)
        messages.success(request, f"Se eliminó: {usuario}.")
        return redirect("usuarios:listado")
    return render(request, "confirmar_baja.html", {"objeto": usuario, "volver": usuario.get_absolute_url()})


# ------------------------------------------------------------------ roles
@solo_internos
def roles(request):
    roles = Rol.objects.annotate(cantidad=Count("usuarios"))
    # Primero los internos y después los externos, en orden alfabético sin tener en cuenta los acentos.
    roles = sorted(roles, key=lambda rol: (not rol.interno, sin_acentos(rol.nombre)))
    return render(request, "usuarios/roles/listado.html", {"roles": roles})


@solo_internos
def rol_detalle(request, pk):
    rol = get_object_or_404(Rol, pk=pk)
    return render(request, "usuarios/roles/detalle.html", {"rol": rol, "usuarios": rol.usuarios.all()})


@solo_internos
def rol_alta(request):
    if request.method == "POST":
        form = RolForm(request.POST)
        if form.is_valid():
            rol = form.save()
            messages.success(request, f"Se dio de alta el rol: {rol}.")
            return redirect(rol)
    else:
        form = RolForm()
    return render(request, "usuarios/roles/form.html", {"form": form, "titulo": "Nuevo rol"})


@solo_internos
def rol_editar(request, pk):
    rol = get_object_or_404(Rol, pk=pk)
    if request.method == "POST":
        form = RolForm(request.POST, instance=rol)
        if form.is_valid():
            form.save()
            messages.success(request, f"Se modificó el rol: {rol}.")
            return redirect(rol)
    else:
        form = RolForm(instance=rol)
    return render(request, "usuarios/roles/form.html", {"form": form, "titulo": f"Editar rol {rol}"})


@solo_internos
def rol_baja(request, pk):
    rol = get_object_or_404(Rol, pk=pk)
    if request.method == "POST":
        try:
            rol.delete()
        except ProtectedError:
            messages.error(request, "No se puede eliminar: hay usuarios con este rol o tickets que pasaron por esta área.")
            return redirect(rol)
        messages.success(request, f"Se eliminó el rol: {rol}.")
        return redirect("usuarios:roles")
    return render(request, "confirmar_baja.html", {"objeto": f"el rol {rol}", "volver": rol.get_absolute_url()})
