from django.shortcuts import render, redirect, get_object_or_404
from django.core.exceptions import ValidationError

from .models import Inscripcion
from .servicios import (
    actualizar_inscripcion,
    crear_inscripcion,
    registrar_nota_final,
    reabrir_inscripcion as srv_reabrir_inscripcion,
)

from alumnos.models import Alumno
from cursos.models import Curso


def _contexto_lista(errores=None, inscripcion=None, editando=False):
    contexto = {
        "cursos": Curso.objects.all(),
        "alumnos": Alumno.objects.all(),
        "inscripciones": Inscripcion.objects.all(),
    }
    if errores:
        contexto["errores"] = errores
    if inscripcion is not None:
        contexto["inscripcion"] = inscripcion
    if editando:
        contexto["editando"] = True
    return contexto


def lista_inscripciones(request):
    if request.method == "POST":
        alumno_id = request.POST.get("alumno")
        curso_id = request.POST.get("curso")
        fecha_inscripcion = request.POST.get("fecha_inscripcion")
        anio_lectivo = request.POST.get("anio_lectivo")
        regularidad = request.POST.get("regularidad") == "on"

        # Verifica que estén presentes todos los datos obligatorios.
        if not all([alumno_id, curso_id, fecha_inscripcion, anio_lectivo]):
            return render(
                request, "inscripciones/inscripciones.html",
                _contexto_lista({
                    "__all__": ["llename los campos obligatorios."]
                }),
            )

        # Obtiene las entidades seleccionadas antes de crear la inscripción.
        try:
            alumno = Alumno.objects.get(id_alumno=alumno_id)
            curso = Curso.objects.get(id_curso=curso_id)
        except (Alumno.DoesNotExist, Curso.DoesNotExist):
            return render(request, "inscripciones/inscripciones.html",
                          _contexto_lista({"__all__":
                                          ["Alumno/curso invalidos"]}))

        try:
            crear_inscripcion(
                alumno=alumno,
                curso=curso,
                fecha_inscripcion=fecha_inscripcion,
                anio_lectivo=int(anio_lectivo),
                regularidad=regularidad,
            )
        except ValidationError as e:
            return render(
                request, "inscripciones/inscripciones.html",
                _contexto_lista(e.message_dict),
            )

        return redirect("inscripciones_inicio")
    return render(request, "inscripciones/inscripciones.html",
                  _contexto_lista())


def asignar_nota(request, pk):
    inscripcion = get_object_or_404(Inscripcion, pk=pk)
    if request.method != "POST":
        return redirect("inscripciones_inicio")
    nota = request.POST.get("nota")
    try:
        registrar_nota_final(inscripcion=inscripcion, nota=nota)
    except ValidationError as e:
        return render(
            request, "inscripciones/inscripciones.html",
            _contexto_lista(e.message_dict),
        )

    return redirect("inscripciones_inicio")


def editar_inscripcion(request, pk):
    inscripcion = get_object_or_404(Inscripcion, pk=pk)

    if request.method == "POST":
        alumno_id = request.POST.get("alumno")
        curso_id = request.POST.get("curso")
        fecha_inscripcion = request.POST.get("fecha_inscripcion")
        anio_lectivo = request.POST.get("anio_lectivo")
        regularidad = request.POST.get("regularidad") == "on"

        if not all([alumno_id, curso_id, fecha_inscripcion, anio_lectivo]):
            return render(
                request, "inscripciones/inscripciones.html",
                _contexto_lista(
                    {"__all__": ["Llene los campos obligatorios."]},
                    inscripcion=inscripcion,
                    editando=True,
                ),
            )

        try:
            alumno = Alumno.objects.get(id_alumno=alumno_id)
            curso = Curso.objects.get(id_curso=curso_id)
        except (Alumno.DoesNotExist, Curso.DoesNotExist):
            return render(
                request, "inscripciones/inscripciones.html",
                _contexto_lista(
                    {"__all__": ["Alumno/curso inválidos"]},
                    inscripcion=inscripcion,
                    editando=True,
                ),
            )

        try:
            actualizar_inscripcion(
                inscripcion=inscripcion,
                alumno=alumno,
                curso=curso,
                fecha_inscripcion=fecha_inscripcion,
                anio_lectivo=int(anio_lectivo),
                regularidad=regularidad,
            )
        except ValidationError as e:
            return render(
                request, "inscripciones/inscripciones.html",
                _contexto_lista(e.message_dict, inscripcion=inscripcion, editando=True), # noqa
            )

        return redirect("inscripciones_inicio")

    return render(
        request, "inscripciones/inscripciones.html",
        _contexto_lista(inscripcion=inscripcion, editando=True),
    )


def eliminar_inscripcion(request, pk):
    inscripcion = get_object_or_404(Inscripcion, pk=pk)
    if request.method == "POST":
        inscripcion.delete()
    return redirect("inscripciones_inicio")


def reabrir_inscripcion(request, pk):
    inscripcion = get_object_or_404(Inscripcion, pk=pk)
    if request.method != "POST":
        return redirect("inscripciones_inicio")

    try:
        srv_reabrir_inscripcion(inscripcion=inscripcion)
    except ValidationError as e:
        return render(
            request, "inscripciones/inscripciones.html",
            _contexto_lista(e.message_dict),
        )

    return redirect("inscripciones_inicio")
