from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic.edit import CreateView
from django.urls import reverse_lazy
from django.core.exceptions import ValidationError
from django.contrib import messages
from django.db import transaction
from .models import Curso, Profesores
from django.db.models.deletion import ProtectedError
from inscripciones.servicios import validar_cupo_actualizado


def _contexto(request, errores=None, curso=None, profesor=None):
    return {
        'cursos': Curso.objects.all(),
        'profesores': Profesores.objects.all(),
        'profesores_disponibles': Profesores.objects.filter(curso__isnull=True),  # noqa
        'errores': errores or {},
        'curso': curso,
        'profesor': profesor,
    }


def lista_cursos(request):
    # Reutiliza un contexto común para los formularios y las listas.
    return render(request, 'cursos/inicio.html', _contexto(request))


def editar_curso(request, pk):
    curso = get_object_or_404(Curso, pk=pk)

    if request.method == 'POST':
        nombre = request.POST.get('nombre', '').strip()
        idioma = request.POST.get('idioma', '').strip()
        nivel = request.POST.get('nivel', '').strip()
        horario = request.POST.get('horario', '').strip()
        cupo = request.POST.get('cupo')
        descripcion = request.POST.get('descripcion', '').strip()
        cuota_mensual = request.POST.get('cuota_mensual')

        if not all([nombre, idioma, nivel, horario, cupo, descripcion, cuota_mensual]):
            return render(request, 'cursos/inicio.html',
                          _contexto(request,
                                    {"__all__": ["Llene los campos obligatorios."]},  # noqa
                                    curso=curso))

        try:
            curso.nombre = nombre
            curso.idioma = idioma
            curso.nivel = nivel
            curso.horario = horario
            curso.cupo = int(cupo)
            curso.descripcion = descripcion
            curso.cuota_mensual = cuota_mensual
            with transaction.atomic():
                curso.full_clean()
                validar_cupo_actualizado(curso=curso, cupo=curso.cupo)
                curso.save()
        except ValidationError as e:
            return render(request, 'cursos/inicio.html',
                          _contexto(request, e.message_dict, curso=curso))  # noqa

        messages.success(request, f"Curso '{curso.nombre}' actualizado.")
        return redirect('lista_cursos')
    return render(request, 'cursos/inicio.html',
                  _contexto(request, curso=curso))


def eliminar_curso(request, pk):
    curso = get_object_or_404(Curso, pk=pk)
    if request.method == "POST":
        try:
            nombre = curso.nombre
            curso.delete()
            messages.success(request, f"Curso '{nombre}' eliminado.")
        except ProtectedError:
            messages.error(
                request,
                f"No se puede eliminar el curso '{curso}' porque tiene "
                f"inscripciones asociadas. Primero eliminá las inscripciones "
                f"desde la sección Inscripciones.",
            )
    return redirect("lista_cursos")


class CursoCreateView(CreateView):
    model = Curso
    fields = ['nombre', 'idioma', 'nivel', 'horario', 'cupo', 'descripcion', 'cuota_mensual']  # noqa
    template_name = 'cursos/inicio.html'
    success_url = reverse_lazy('lista_cursos')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        form = ctx.get('form')
        errores = form.errors if form and form.errors else {}
        ctx.update(_contexto(self.request, errores=errores))
        ctx['form_curso'] = form
        return ctx

    def form_valid(self, form):
        messages.success(self.request, f"Curso '{form.instance.nombre}' creado.")  # noqa
        return super().form_valid(form)


def editar_profesor(request, pk):
    profesor = get_object_or_404(Profesores, pk=pk)

    if request.method == 'POST':
        legajo = request.POST.get('legajo', '').strip()
        DNI = request.POST.get('DNI', '').strip()
        nombre = request.POST.get('nombre', '').strip()
        apellido = request.POST.get('apellido', '').strip()
        telefono = request.POST.get('telefono', '').strip()
        mail = request.POST.get('mail', '').strip()
        direccion = request.POST.get('direccion', '').strip()

        if not all([legajo, DNI, nombre, apellido, telefono, mail, direccion]):
            return render(request, 'cursos/inicio.html',
                          _contexto(request,
                                    {"__all__": ["Llene los campos obligatorios."]},  # noqa
                                    profesor=profesor))

        try:
            profesor.legajo = legajo
            profesor.DNI = DNI
            profesor.nombre = nombre
            profesor.apellido = apellido
            profesor.telefono = telefono
            profesor.mail = mail
            profesor.direccion = direccion
            profesor.full_clean()
            profesor.save()
        except ValidationError as e:
            return render(request, 'cursos/inicio.html',
                          _contexto(request, e.message_dict, profesor=profesor))  # noqa

        messages.success(request, f"Profesor '{profesor}' actualizado.")
        return redirect('lista_cursos')
    return render(request, 'cursos/inicio.html',
                  _contexto(request, profesor=profesor))


def eliminar_profesor(request, pk):
    profesor = get_object_or_404(Profesores, pk=pk)
    if request.method == 'POST':
        nombre = str(profesor)
        profesor.delete()
        messages.success(request, f"Profesor '{nombre}' eliminado.")
    return redirect('lista_cursos')


class ProfesorCreateView(CreateView):
    model = Profesores
    fields = ['legajo', 'DNI', 'nombre', 'apellido', 'telefono', 'mail', 'direccion']  # noqa
    template_name = 'cursos/inicio.html'
    success_url = reverse_lazy('lista_cursos')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        form = ctx.get('form')
        errores = form.errors if form and form.errors else {}
        ctx.update(_contexto(self.request, errores=errores))
        ctx['form_profesor'] = form
        return ctx

    def form_valid(self, form):
        messages.success(self.request, f"Profesor '{form.instance}' creado.")
        return super().form_valid(form)


def quitar_profesor(request, curso_pk):
    curso = get_object_or_404(Curso, pk=curso_pk)
    if request.method == 'POST':
        curso.profesor = None
        curso.save()
        messages.success(request, "Profesor desvinculado.")
    return redirect('lista_cursos')


def asignar_profesor(request, curso_pk):
    curso = get_object_or_404(Curso, pk=curso_pk)
    if request.method == 'POST':
        profesor_pk = request.POST.get('profesor_pk')
        if profesor_pk:
            profesor = get_object_or_404(Profesores, pk=profesor_pk)
            if not Curso.objects.filter(profesor=profesor).exists():
                curso.profesor = profesor
                curso.save()
                messages.success(request, "Profesor asignado.")
            else:
                messages.error(request, "Ese profesor ya tiene un curso asignado.")  # noqa
    return redirect('lista_cursos')
