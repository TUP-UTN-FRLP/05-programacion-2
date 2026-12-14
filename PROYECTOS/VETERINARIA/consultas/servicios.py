"""Reglas de negocio de las consultas."""
from django.db import transaction

from .models import Consulta, Tratamiento, VacunaAplicada


def registrar_consulta(*, turno, importe, diagnostico='', vacunas=(), tratamientos=()):
    """Registra la consulta de un turno, con sus vacunas y tratamientos.

    Reglas (las validan los modelos y las ejecuta este servicio todo junto):
    - el turno tiene que estar pendiente y su hora ya tiene que haber llegado;
    - la mascota tiene que estar activa;
    - el importe es mayor que 0;
    - al guardar, el turno pasa a atendido.

    vacunas:      lista de dicts {'vacuna': Vacuna, 'fecha_refuerzo': date o None}
    tratamientos: lista de dicts {'medicamento': Medicamento, 'dosis': str, 'duracion_dias': int}
    """
    with transaction.atomic():
        consulta = Consulta(turno=turno, diagnostico=diagnostico, importe=importe)
        consulta.full_clean()
        consulta.save()

        for datos in vacunas:
            aplicada = VacunaAplicada(
                consulta=consulta,
                vacuna=datos['vacuna'],
                fecha_refuerzo=datos.get('fecha_refuerzo'),
            )
            aplicada.full_clean()
            aplicada.save()

        for datos in tratamientos:
            tratamiento = Tratamiento(
                consulta=consulta,
                medicamento=datos['medicamento'],
                dosis=datos['dosis'],
                duracion_dias=datos['duracion_dias'],
            )
            tratamiento.full_clean()
            tratamiento.save()
    return consulta
