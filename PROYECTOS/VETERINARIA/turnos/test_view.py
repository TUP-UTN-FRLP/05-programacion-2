from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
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


def dia_futuro(dias=3, hora=10):
    """Un instante futuro (lunes a sábado), en punto, dentro del horario de atención."""
    base = timezone.localtime(timezone.now()) + timedelta(days=dias)
    if base.weekday() == 6:
        base += timedelta(days=1)
    return base.replace(hour=hora, minute=0, second=0, microsecond=0)


class PantallasDeTurnosTests(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user(username='recepcion', password='x', is_staff=True)
        self.client.force_login(self.usuario)
        self.vet = Veterinario.objects.create(nombre='Lopez', apellido='Lopez', dni='41000001', matricula='MP-1')
        dueno = PersonaFisica.objects.create(
            nombre='Ana', apellido='Garcia', dni='30111222',
            cuit_cuil=cuit_valido('2730111222'), fecha_nacimiento='1990-01-01')
        especie = Especie.objects.create(nombre='Perro')
        raza = Raza.objects.create(especie=especie, nombre='Mestizo')
        self.mascota = Mascota.objects.create(raza=raza, nombre='Pupi', sexo='M')
        MascotaDuenio.objects.create(mascota=self.mascota, duenio=dueno, es_principal=True)
        self.horario = dia_futuro()

    def _datos_reserva(self, **cambios):
        datos = {
            'mascota': self.mascota.pk,
            'motivo': 'Control',
            'veterinario': self.vet.pk,
            'fecha_hora': self.horario.strftime('%Y-%m-%dT%H:%M'),
        }
        datos.update(cambios)
        return datos

    def test_sin_sesion_redirige_al_login(self):
        self.client.logout()
        respuesta = self.client.get(reverse('turnos:lista'))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn('login', respuesta.url)

    def test_la_agenda_sin_filtros_muestra_el_formulario(self):
        respuesta = self.client.get(reverse('turnos:agenda'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Ver horarios')

    def test_la_agenda_muestra_horarios_libres_y_oculta_los_ocupados(self):
        Turno.objects.create(mascota=self.mascota, veterinario=self.vet,
                             fecha_hora=self.horario, motivo='Ocupado')
        respuesta = self.client.get(reverse('turnos:agenda'), {
            'veterinario': self.vet.pk, 'fecha': self.horario.date().isoformat()})
        libres = [h['hora'].hour for h in respuesta.context['libres']]
        self.assertNotIn(10, libres)
        self.assertIn(11, libres)

    def test_reservar_sin_horario_pide_elegir_en_la_agenda(self):
        respuesta = self.client.get(reverse('turnos:reservar'))
        self.assertContains(respuesta, 'primero elegí un horario libre')

    def test_reservar_con_horario_muestra_el_resumen(self):
        respuesta = self.client.get(reverse('turnos:reservar'), {
            'veterinario': self.vet.pk,
            'fecha_hora': self.horario.strftime('%Y-%m-%dT%H:%M')})
        self.assertContains(respuesta, 'Lopez')
        self.assertContains(respuesta, '10:00')

    def test_reservar_crea_el_turno_y_guarda_quien_lo_saco(self):
        respuesta = self.client.post(reverse('turnos:reservar'), self._datos_reserva())
        turno = Turno.objects.get()
        self.assertRedirects(respuesta, reverse('turnos:detalle', args=[turno.pk]))
        self.assertEqual(turno.creado_por, self.usuario)
        self.assertEqual(turno.estado, Turno.Estado.PENDIENTE)

    def test_reservar_un_horario_ocupado_muestra_el_error_y_no_crea_otro(self):
        Turno.objects.create(mascota=self.mascota, veterinario=self.vet,
                             fecha_hora=self.horario, motivo='Ocupado')
        respuesta = self.client.post(reverse('turnos:reservar'), self._datos_reserva())
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(Turno.objects.count(), 1)
        self.assertTrue(any('ocupado' in str(m) for m in respuesta.context['messages']))

    def test_la_lista_filtra_por_estado(self):
        pendiente = Turno.objects.create(mascota=self.mascota, veterinario=self.vet,
                                         fecha_hora=self.horario, motivo='A')
        cancelado = Turno.objects.create(mascota=self.mascota, veterinario=self.vet,
                                         fecha_hora=self.horario + timedelta(hours=1),
                                         motivo='B', estado=Turno.Estado.CANCELADO)
        respuesta = self.client.get(reverse('turnos:lista'), {'estado': 'CANCELADO'})
        self.assertEqual(list(respuesta.context['turnos']), [cancelado])
        self.assertNotIn(pendiente, respuesta.context['turnos'])

    def test_el_detalle_muestra_el_turno(self):
        turno = Turno.objects.create(mascota=self.mascota, veterinario=self.vet,
                                     fecha_hora=self.horario, motivo='Control')
        respuesta = self.client.get(reverse('turnos:detalle', args=[turno.pk]))
        self.assertContains(respuesta, 'Pupi')
        self.assertContains(respuesta, 'Cancelar turno')

    def test_cancelar_pide_confirmacion_y_luego_cancela(self):
        turno = Turno.objects.create(mascota=self.mascota, veterinario=self.vet,
                                     fecha_hora=self.horario, motivo='Control')
        confirmacion = self.client.get(reverse('turnos:cancelar', args=[turno.pk]))
        self.assertContains(confirmacion, 'Sí, cancelar')
        self.client.post(reverse('turnos:cancelar', args=[turno.pk]))
        turno.refresh_from_db()
        self.assertEqual(turno.estado, Turno.Estado.CANCELADO)

    def test_cancelar_un_turno_ya_cancelado_avisa_sin_romper(self):
        turno = Turno.objects.create(mascota=self.mascota, veterinario=self.vet,
                                     fecha_hora=self.horario, motivo='Control',
                                     estado=Turno.Estado.CANCELADO)
        respuesta = self.client.post(reverse('turnos:cancelar', args=[turno.pk]), follow=True)
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(any('pendiente' in str(m) for m in respuesta.context['messages']))