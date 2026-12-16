from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.utils import timezone

from duenios.models import PersonaFisica
from mascotas.models import Especie, Mascota, MascotaDuenio, Raza
from turnos.models import Turno
from veterinarios.models import Veterinario

Usuario = get_user_model()


def cuit_valido(base):
    pesos = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]
    suma = sum(int(d) * p for d, p in zip(base, pesos))
    v = 11 - (suma % 11)
    v = 0 if v == 11 else 9 if v == 10 else v
    return base + str(v)


def crear_duenio(dni="30111222", nombre="Ana", con_usuario=False):
    persona = PersonaFisica.objects.create(
        nombre=nombre, apellido="Garcia", dni=dni,
        cuit_cuil=cuit_valido("27" + dni), fecha_nacimiento="1990-01-01",
    )
    if con_usuario:
        persona.user = Usuario.objects.create_user(username=dni, password="x")
        persona.save()
    return persona


def crear_mascota(duenio=None, nombre="Pupi", activa=True):
    especie, _ = Especie.objects.get_or_create(nombre="Perro")
    raza, _ = Raza.objects.get_or_create(especie=especie, nombre="Mestizo")
    mascota = Mascota.objects.create(raza=raza, nombre=nombre, sexo="M", activa=activa)
    if duenio:
        MascotaDuenio.objects.create(mascota=mascota, duenio=duenio, es_principal=True)
    return mascota


def crear_veterinario(matricula="MP-1"):
    # El DNI es único y es el usuario de la cuenta que se crea con el veterinario.
    dni = f"41{int(''.join(c for c in matricula if c.isdigit()) or 0):06d}"
    return Veterinario.objects.create(nombre="Lopez", apellido="Lopez", dni=dni, matricula=matricula)


def dia_futuro(dias=3, hora=10):
    """Un instante futuro, en punto, dentro del horario de atención."""
    base = timezone.localtime(timezone.now()) + timedelta(days=dias)
    return base.replace(hour=hora, minute=0, second=0, microsecond=0)


from consultas import servicios
from consultas.models import Consulta, Medicamento, Tratamiento, Vacuna, VacunaAplicada


class RegistrarConsultaTests(TestCase):
    def setUp(self):
        self.vet = crear_veterinario()
        self.mascota = crear_mascota(crear_duenio())
        self.vacuna = Vacuna.objects.create(nombre="Antirrabica")
        self.medicamento = Medicamento.objects.create(nombre="Ivermectina")

    def _turno(self, delta=timedelta(hours=-3)):
        base = timezone.now().replace(minute=0, second=0, microsecond=0)
        return Turno.objects.create(
            mascota=self.mascota, veterinario=self.vet,
            fecha_hora=base + delta, motivo="Control",
        )

    def test_registrar_pasa_el_turno_a_atendido_y_guarda_los_renglones(self):
        turno = self._turno()
        consulta = servicios.registrar_consulta(
            turno=turno, importe=15000, diagnostico="Sano",
            vacunas=[{"vacuna": self.vacuna, "fecha_refuerzo": timezone.localdate() + timedelta(days=365)}],
            tratamientos=[{"medicamento": self.medicamento, "dosis": "1 comprimido", "duracion_dias": 3}],
        )
        turno.refresh_from_db()
        self.assertEqual(turno.estado, Turno.Estado.ATENDIDO)
        self.assertEqual(consulta.vacunas_aplicadas.count(), 1)
        self.assertEqual(consulta.tratamientos.count(), 1)

    def test_no_se_registra_la_consulta_de_un_turno_futuro(self):
        turno = self._turno(timedelta(hours=5))
        with self.assertRaises(ValidationError):
            servicios.registrar_consulta(turno=turno, importe=100)
        self.assertEqual(Consulta.objects.count(), 0)

    def test_el_importe_tiene_que_ser_mayor_que_cero(self):
        with self.assertRaises(ValidationError):
            servicios.registrar_consulta(turno=self._turno(), importe=0)

    def test_un_turno_atendido_no_genera_otra_consulta(self):
        turno = self._turno()
        servicios.registrar_consulta(turno=turno, importe=100)
        turno.refresh_from_db()
        with self.assertRaises(ValidationError):
            servicios.registrar_consulta(turno=turno, importe=200)

    def test_si_falla_un_renglon_no_queda_nada_guardado(self):
        turno = self._turno()
        with self.assertRaises(ValidationError):
            servicios.registrar_consulta(
                turno=turno, importe=100,
                vacunas=[{"vacuna": self.vacuna,
                          "fecha_refuerzo": timezone.localdate() - timedelta(days=30)}],
            )
        turno.refresh_from_db()
        self.assertEqual(Consulta.objects.count(), 0)
        self.assertEqual(turno.estado, Turno.Estado.PENDIENTE)
