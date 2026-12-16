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
    """Un instante futuro (lunes a sábado), en punto, dentro del horario de atención."""
    base = timezone.localtime(timezone.now()) + timedelta(days=dias)
    if base.weekday() == 6:
        base += timedelta(days=1)
    return base.replace(hour=hora, minute=0, second=0, microsecond=0)


from turnos import servicios


class ReservaTests(TestCase):
    def setUp(self):
        self.vet = crear_veterinario()
        self.mascota = crear_mascota(crear_duenio())

    def test_reservar_un_turno(self):
        turno = servicios.reservar_turno(
            mascota=self.mascota, veterinario=self.vet,
            fecha_hora=dia_futuro(), motivo="Control",
        )
        self.assertEqual(turno.estado, Turno.Estado.PENDIENTE)

    def test_fuera_del_horario_de_atencion(self):
        with self.assertRaises(ValidationError):
            servicios.reservar_turno(
                mascota=self.mascota, veterinario=self.vet,
                fecha_hora=dia_futuro(hora=22), motivo="Control",
            )

    def test_el_bloque_ocupado_no_se_puede_reservar(self):
        servicios.reservar_turno(
            mascota=self.mascota, veterinario=self.vet,
            fecha_hora=dia_futuro(), motivo="Control",
        )
        with self.assertRaisesMessage(ValidationError, 'ocupado'):
            servicios.reservar_turno(
                mascota=crear_mascota(nombre="Otro"), veterinario=self.vet,
                fecha_hora=dia_futuro(), motivo="Vacuna",
            )

    def test_horarios_libres_excluye_ocupados_y_respeta_el_horario(self):
        reservado = dia_futuro(hora=10)
        servicios.reservar_turno(
            mascota=self.mascota, veterinario=self.vet,
            fecha_hora=reservado, motivo="Control",
        )
        libres = servicios.horarios_libres(self.vet, reservado.date())
        self.assertNotIn(reservado, libres)
        horas = [timezone.localtime(h).hour for h in libres]
        self.assertEqual(min(horas), 9)
        self.assertEqual(max(horas), 17)


class CancelacionTests(TestCase):
    def setUp(self):
        self.vet = crear_veterinario()
        self.duenio = crear_duenio(con_usuario=True)
        self.mascota = crear_mascota(self.duenio)
        self.personal = Usuario.objects.create_user(username="recep", password="x", is_staff=True)

    def _turno(self, fecha_hora):
        # Los turnos reales siempre empiezan en punto (bloques de la grilla).
        fecha_hora = fecha_hora.replace(minute=0, second=0, microsecond=0)
        return Turno.objects.create(
            mascota=self.mascota, veterinario=self.vet,
            fecha_hora=fecha_hora, motivo="Control",
        )

    def test_el_dueno_cancela_con_mas_de_24_horas(self):
        turno = self._turno(dia_futuro(dias=3))
        servicios.cancelar_turno(turno, usuario=self.duenio.user)
        turno.refresh_from_db()
        self.assertEqual(turno.estado, Turno.Estado.CANCELADO)

    def test_el_dueno_no_cancela_con_menos_de_24_horas(self):
        turno = self._turno(timezone.now() + timedelta(hours=5))
        with self.assertRaises(ValidationError):
            servicios.cancelar_turno(turno, usuario=self.duenio.user)

    def test_el_personal_cancela_siempre(self):
        turno = self._turno(timezone.now() + timedelta(hours=1))
        servicios.cancelar_turno(turno, usuario=self.personal)
        turno.refresh_from_db()
        self.assertEqual(turno.estado, Turno.Estado.CANCELADO)

    def test_un_dueno_no_cancela_el_turno_de_otro(self):
        ajeno = crear_duenio("28999888", "Luis", con_usuario=True)
        turno = self._turno(dia_futuro(dias=3))
        with self.assertRaises(PermissionDenied):
            servicios.cancelar_turno(turno, usuario=ajeno.user)

    def test_solo_se_cancela_un_turno_pendiente(self):
        turno = self._turno(dia_futuro(dias=3))
        servicios.cancelar_turno(turno, usuario=self.personal)
        with self.assertRaises(ValidationError):
            servicios.cancelar_turno(turno, usuario=self.personal)