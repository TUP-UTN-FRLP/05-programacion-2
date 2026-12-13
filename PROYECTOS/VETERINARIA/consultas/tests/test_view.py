from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from consultas import servicios
from consultas.models import Consulta, Medicamento, Vacuna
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


def datos_consulta(importe='15000', diagnostico='Sano', vacunas=(), tratamientos=()):
    """Arma lo que el navegador envía: la consulta y las filas de vacunas y tratamientos."""
    datos = {
        'importe': importe, 'diagnostico': diagnostico,
        'vacunas-TOTAL_FORMS': '3', 'vacunas-INITIAL_FORMS': '0',
        'vacunas-MIN_NUM_FORMS': '0', 'vacunas-MAX_NUM_FORMS': '1000',
        'tratamientos-TOTAL_FORMS': '3', 'tratamientos-INITIAL_FORMS': '0',
        'tratamientos-MIN_NUM_FORMS': '0', 'tratamientos-MAX_NUM_FORMS': '1000',
    }
    for i, (vacuna, refuerzo) in enumerate(vacunas):
        datos[f'vacunas-{i}-vacuna'] = vacuna
        datos[f'vacunas-{i}-fecha_refuerzo'] = refuerzo
    for i, (medicamento, dosis, dias) in enumerate(tratamientos):
        datos[f'tratamientos-{i}-medicamento'] = medicamento
        datos[f'tratamientos-{i}-dosis'] = dosis
        datos[f'tratamientos-{i}-duracion_dias'] = dias
    return datos


class PantallasDeConsultasTests(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user(username='recepcion', password='x', is_staff=True)
        self.client.force_login(self.usuario)
        self.vet = Veterinario.objects.create(nombre='Lopez', apellido='Lopez', matricula='MP-1')
        dueno = PersonaFisica.objects.create(
            nombre='Ana', apellido='Garcia', dni='30111222',
            cuit_cuil=cuit_valido('2730111222'), fecha_nacimiento='1990-01-01')
        especie = Especie.objects.create(nombre='Perro')
        self.raza = Raza.objects.create(especie=especie, nombre='Mestizo')
        self.mascota = Mascota.objects.create(raza=self.raza, nombre='Pupi', sexo='M')
        MascotaDuenio.objects.create(mascota=self.mascota, duenio=dueno, es_principal=True)
        self.vacuna = Vacuna.objects.create(nombre='Antirrabica')
        self.medicamento = Medicamento.objects.create(nombre='Ivermectina')

    def _turno(self, horas=-3, mascota=None, estado=Turno.Estado.PENDIENTE):
        base = timezone.now().replace(minute=0, second=0, microsecond=0)
        return Turno.objects.create(
            mascota=mascota or self.mascota, veterinario=self.vet,
            fecha_hora=base + timedelta(hours=horas), motivo='Control', estado=estado)

    def _url_registrar(self, turno):
        return reverse('consultas:registrar', args=[turno.pk])

    # ---------- turnos por atender ----------
    def test_sin_sesion_redirige_al_login(self):
        self.client.logout()
        respuesta = self.client.get(reverse('consultas:por_atender'))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn('login', respuesta.url)

    def test_por_atender_muestra_solo_pendientes_con_la_hora_llegada(self):
        listo = self._turno(horas=-3)
        self._turno(horas=5)                                          # todavía no llegó
        self._turno(horas=-4, estado=Turno.Estado.ATENDIDO)           # ya atendido
        inactiva = Mascota.objects.create(raza=self.raza, nombre='Vieja', sexo='H', activa=False)
        self._turno(horas=-5, mascota=inactiva)                       # mascota inactiva
        respuesta = self.client.get(reverse('consultas:por_atender'))
        self.assertEqual(list(respuesta.context['turnos']), [listo])

    # ---------- registrar ----------
    def test_registrar_muestra_el_formulario_con_los_datos_del_turno(self):
        respuesta = self.client.get(self._url_registrar(self._turno()))
        self.assertContains(respuesta, 'Pupi')
        self.assertContains(respuesta, 'Registrar consulta')
        self.assertContains(respuesta, 'vacunas-TOTAL_FORMS')

    def test_registrar_crea_la_consulta_con_sus_renglones_y_atiende_el_turno(self):
        turno = self._turno()
        refuerzo = (timezone.localdate() + timedelta(days=30)).isoformat()
        respuesta = self.client.post(self._url_registrar(turno), datos_consulta(
            vacunas=[(self.vacuna.pk, refuerzo)],
            tratamientos=[(self.medicamento.pk, '1 comprimido', '3')]))
        consulta = Consulta.objects.get()
        self.assertRedirects(respuesta, reverse('consultas:detalle', args=[consulta.pk]))
        turno.refresh_from_db()
        self.assertEqual(turno.estado, Turno.Estado.ATENDIDO)
        self.assertEqual(consulta.vacunas_aplicadas.count(), 1)
        self.assertEqual(consulta.tratamientos.count(), 1)

    def test_registrar_sin_vacunas_ni_tratamientos_funciona(self):
        self.client.post(self._url_registrar(self._turno()), datos_consulta())
        consulta = Consulta.objects.get()
        self.assertEqual(consulta.vacunas_aplicadas.count(), 0)
        self.assertEqual(consulta.tratamientos.count(), 0)

    def test_importe_en_cero_no_registra_nada(self):
        turno = self._turno()
        respuesta = self.client.post(self._url_registrar(turno), datos_consulta(importe='0'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(Consulta.objects.count(), 0)
        turno.refresh_from_db()
        self.assertEqual(turno.estado, Turno.Estado.PENDIENTE)

    def test_una_fila_de_tratamiento_incompleta_se_rechaza(self):
        respuesta = self.client.post(self._url_registrar(self._turno()), datos_consulta(
            tratamientos=[(self.medicamento.pk, '', '')]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(Consulta.objects.count(), 0)

    def test_un_turno_futuro_no_se_puede_atender(self):
        turno = self._turno(horas=5)
        respuesta = self.client.get(self._url_registrar(turno), follow=True)
        self.assertRedirects(respuesta, reverse('turnos:detalle', args=[turno.pk]))
        self.assertTrue(any('hora' in str(m) for m in respuesta.context['messages']))

    def test_un_turno_con_consulta_lleva_al_detalle_de_la_consulta(self):
        turno = self._turno()
        consulta = servicios.registrar_consulta(turno=turno, importe=100)
        respuesta = self.client.get(self._url_registrar(turno))
        self.assertRedirects(respuesta, reverse('consultas:detalle', args=[consulta.pk]))

    # ---------- detalle, listado y botón en el turno ----------
    def test_el_detalle_muestra_diagnostico_vacunas_y_tratamientos(self):
        consulta = servicios.registrar_consulta(
            turno=self._turno(), importe=15000, diagnostico='Otitis leve',
            vacunas=[{'vacuna': self.vacuna, 'fecha_refuerzo': None}],
            tratamientos=[{'medicamento': self.medicamento, 'dosis': '1 comprimido', 'duracion_dias': 3}])
        respuesta = self.client.get(reverse('consultas:detalle', args=[consulta.pk]))
        self.assertContains(respuesta, 'Otitis leve')
        self.assertContains(respuesta, 'Antirrabica')
        self.assertContains(respuesta, 'Ivermectina')

    def test_la_lista_busca_por_nombre_de_mascota(self):
        otra = Mascota.objects.create(raza=self.raza, nombre='Firulais', sexo='M')
        servicios.registrar_consulta(turno=self._turno(horas=-3), importe=100)
        servicios.registrar_consulta(turno=self._turno(horas=-4, mascota=otra), importe=200)
        todas = self.client.get(reverse('consultas:lista'))
        buscadas = self.client.get(reverse('consultas:lista'), {'q': 'firu'})
        self.assertEqual(len(todas.context['consultas']), 2)
        self.assertEqual(len(buscadas.context['consultas']), 1)

    def test_el_turno_ofrece_registrar_la_consulta_solo_cuando_esta_listo(self):
        listo = self._turno(horas=-3)
        futuro = self._turno(horas=5)
        self.assertContains(self.client.get(reverse('turnos:detalle', args=[listo.pk])),
                            'Registrar consulta')
        self.assertNotContains(self.client.get(reverse('turnos:detalle', args=[futuro.pk])),
                               'Registrar consulta')
