"""Reglas de negocio para altas y modificaciones de inscripciones."""

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Inscripcion


def _validar_cupo(curso, *, inscripcion=None):
    inscriptos_activos = Inscripcion.objects.filter(
        curso=curso, regularidad=True
    )
    if inscripcion is not None and inscripcion.pk is not None:
        inscriptos_activos = inscriptos_activos.exclude(pk=inscripcion.pk)

    if inscriptos_activos.count() >= curso.cupo:
        raise ValidationError({
            "curso": (
                f"El curso «{curso}» alcanzó su cupo máximo "
                f"({curso.cupo} inscriptos activos)."
            )
        })


@transaction.atomic
def validar_cupo_actualizado(*, curso, cupo):
    if curso.pk is None:
        return

    curso = curso.__class__.objects.select_for_update().get(pk=curso.pk)
    inscriptos_activos = Inscripcion.objects.filter(
        curso=curso,
        regularidad=True,
    ).count()

    if inscriptos_activos > cupo:
        raise ValidationError({
            "cupo": (
                f"El curso tiene {inscriptos_activos} inscriptos activos; "
                f"el cupo no puede reducirse a {cupo}."
            )
        })


def _validar_alumno_activo(alumno):
    if not alumno.estado:
        raise ValidationError({
            "alumno": (
                f"El alumno «{alumno}» está dado de baja. "
                f"No se puede inscribir a un alumno inactivo."
            )
        })


def _validar_nota(nota):
    if nota is None or nota == "":
        return

    try:
        nota_num = float(nota)
    except (TypeError, ValueError):
        raise ValidationError({
            "nota_final": "La nota debe ser un número."
        })

    if nota_num < 1 or nota_num > 10:
        raise ValidationError({
            "nota_final": "La nota final debe estar entre 1 y 10."
        })


def _validar_no_repite_curso_activo(alumno, curso, *, inscripcion=None):
    inscripciones_activas = Inscripcion.objects.filter(
        alumno=alumno, curso=curso, regularidad=True
    )
    if inscripcion is not None and inscripcion.pk is not None:
        inscripciones_activas = inscripciones_activas.exclude(
            pk=inscripcion.pk
        )

    if inscripciones_activas.exists():
        raise ValidationError({
            "alumno": (
                f"El alumno «{alumno}» ya tiene una inscripción activa "
                f"en el curso «{curso}». Para repetirlo, primero hay que "
                f"marcar la inscripción anterior como no regular."
            )
        })


def validar_reglas_inscripcion(*, alumno, curso, regularidad, inscripcion=None):  # noqa
    if not regularidad:
        return

    _validar_alumno_activo(alumno)
    _validar_cupo(curso, inscripcion=inscripcion)
    _validar_no_repite_curso_activo(
        alumno,
        curso,
        inscripcion=inscripcion,
    )


@transaction.atomic
def guardar_inscripcion(*, alumno, curso, fecha_inscripcion, anio_lectivo,
                        regularidad, nota_final=None, inscripcion=None):
    curso = curso.__class__.objects.select_for_update().get(pk=curso.pk)

    if inscripcion is not None and inscripcion.pk is not None:
        inscripcion = Inscripcion.objects.select_for_update().get(
            pk=inscripcion.pk
        )

    validar_reglas_inscripcion(
        alumno=alumno,
        curso=curso,
        regularidad=regularidad,
        inscripcion=inscripcion,
    )

    if inscripcion is None:
        inscripcion = Inscripcion()

    inscripcion.alumno = alumno
    inscripcion.curso = curso
    inscripcion.fecha_inscripcion = fecha_inscripcion
    inscripcion.anio_lectivo = anio_lectivo
    inscripcion.regularidad = regularidad
    inscripcion.nota_final = nota_final
    inscripcion.full_clean()
    inscripcion.save()
    return inscripcion


def crear_inscripcion(*, alumno, curso, fecha_inscripcion,
                      anio_lectivo, regularidad):
    """Crea una inscripción aplicando las reglas de negocio."""
    return guardar_inscripcion(
        alumno=alumno,
        curso=curso,
        fecha_inscripcion=fecha_inscripcion,
        anio_lectivo=anio_lectivo,
        regularidad=regularidad,
    )


def actualizar_inscripcion(*, inscripcion, alumno, curso, fecha_inscripcion,
                           anio_lectivo, regularidad):
    """Actualiza una inscripción sin permitir eludir las reglas de negocio."""
    return guardar_inscripcion(
        inscripcion=inscripcion,
        alumno=alumno,
        curso=curso,
        fecha_inscripcion=fecha_inscripcion,
        anio_lectivo=anio_lectivo,
        regularidad=regularidad,
        nota_final=inscripcion.nota_final,
    )


def registrar_nota_final(*, inscripcion, nota):
    """
    Asigna la nota final y marca la inscripción como no regular.
    Valida el rango permitido y las restricciones del modelo.
    """
    if not inscripcion.regularidad:
        raise ValidationError({
            "regularidad": (
                "La inscripción ya está finalizada. "
                "Reabrala si necesita corregir la nota."
            )
        })

    _validar_nota(nota)

    inscripcion.nota_final = nota
    inscripcion.regularidad = False
    inscripcion.full_clean()
    inscripcion.save()
    return inscripcion


@transaction.atomic
def reabrir_inscripcion(*, inscripcion):
    """Revierte el cierre para corregir una nota mal cargada."""
    inscripcion = Inscripcion.objects.select_for_update().get(pk=inscripcion.pk) # noqa
    if inscripcion.regularidad:
        raise ValidationError({
            "regularidad": "La inscripción ya está activa."
        })

    return guardar_inscripcion(
        inscripcion=inscripcion,
        alumno=inscripcion.alumno,
        curso=inscripcion.curso,
        fecha_inscripcion=inscripcion.fecha_inscripcion,
        anio_lectivo=inscripcion.anio_lectivo,
        regularidad=True,
        nota_final=None,
    )
