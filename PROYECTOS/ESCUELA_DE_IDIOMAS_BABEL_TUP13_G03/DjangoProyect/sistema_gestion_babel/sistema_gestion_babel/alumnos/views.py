from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse, reverse_lazy
from django.views.generic.edit import CreateView
from .models import Alumno
from django.core.exceptions import ValidationError
from django.contrib import messages
from django.db.models.deletion import ProtectedError


def _filtrar_alumnos(request):
    alumnos = Alumno.objects.all()
    dni = request.GET.get("dni", "").strip()
    if dni:
        if dni.isdigit():
            alumnos = alumnos.filter(dni__startswith=dni)
        else:
            alumnos = alumnos.none()
    return alumnos


def _contexto_lista(request, errores=None, alumno=None):
    return {
        "alumnos": _filtrar_alumnos(request),
        "errores": errores or {},
        "alumno": alumno,
    }


def lista_alumnos(request):
    if request.method == "POST":
        nombre = request.POST.get("nombre", "").strip()
        apellido = request.POST.get("apellido", "").strip()
        dni = request.POST.get("dni", "").strip()
        telefono = request.POST.get("telefono", "").strip()
        fecha_nacimiento = request.POST.get("fecha_nacimiento")
        estado = request.POST.get("estado") == "True"

        # Comprueba los datos requeridos antes de construir el modelo.
        if not all([nombre, apellido, dni, telefono, fecha_nacimiento]):
            return render(
                request, "alumnos/alumnos.html",
                _contexto_lista(request, {
                    "__all__": ["llene los campos obligatorios."]
                }),
            )

        # El modelo aplica los validadores y normaliza los datos.
        try:
            alumno = Alumno(
                nombre=nombre,
                apellido=apellido,
                dni=dni,
                telefono=telefono,
                fecha_nacimiento=fecha_nacimiento,
                estado=estado,
            )
            alumno.full_clean()
            alumno.save()
        except ValidationError as e:
            return render(
                request, "alumnos/alumnos.html",
                _contexto_lista(request, e.message_dict),
            )

        return redirect("alumnos_inicio")

    return render(request, "alumnos/alumnos.html", _contexto_lista(request))


def editar_alumno(request, pk):
    alumno = get_object_or_404(Alumno, pk=pk)

    if request.method == "POST":
        nombre = request.POST.get("nombre", "").strip()
        apellido = request.POST.get("apellido", "").strip()
        dni = request.POST.get("dni", "").strip()
        telefono = request.POST.get("telefono", "").strip()
        fecha_nacimiento = request.POST.get("fecha_nacimiento")
        estado = request.POST.get("estado") == "True"

        if not all([nombre, apellido, dni, telefono, fecha_nacimiento]):
            return render(
                request, "alumnos/alumnos.html",
                _contexto_lista(
                    request,
                    {"__all__": ["Llene los campos obligatorios."]},
                    alumno=alumno,
                ),
            )

        try:
            alumno.nombre = nombre
            alumno.apellido = apellido
            alumno.dni = dni
            alumno.telefono = telefono
            alumno.fecha_nacimiento = fecha_nacimiento
            alumno.estado = estado
            alumno.full_clean()
            alumno.save()
        except ValidationError as e:
            return render(
                request, "alumnos/alumnos.html",
                _contexto_lista(request, e.message_dict, alumno=alumno),
            )

        return redirect("alumnos_inicio")

    return render(
        request, "alumnos/alumnos.html",
        _contexto_lista(request, alumno=alumno),
    )


def eliminar_alumno(request, pk):
    alumno = get_object_or_404(Alumno, pk=pk)
    if request.method == "POST":
        try:
            alumno.delete()
            messages.success(request, f"Alumno '{alumno}' eliminado.")
        except ProtectedError:
            messages.error(
                request,
                f"No se puede eliminar a '{alumno}' porque tiene inscripciones"
                f"asociadas (activas o finalizadas). Si querés darlo de baja, "
                f"marcalo como inactivo en Editar.",
            )

    url = reverse("alumnos_inicio")
    dni = request.POST.get("dni", "").strip()
    if dni:
        url += f"?dni={dni}"
    return redirect(url)
