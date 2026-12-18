from datetime import datetime, timedelta
from unittest.mock import patch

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
        self.vet = Veterinario.objects.create(nombre='Lopez', apellido='Lopez', dni='41000001', matricula='MP-1')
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

    def _por_atender(self, usuario, ahora):
        """Pide la pantalla como `usuario`, con el reloj fijo en `ahora`."""
        self.client.force_login(usuario)
        with patch('django.utils.timezone.now', return_value=ahora):
            return self.client.get(reverse('consultas:por_atender'))

    def _armar_el_dia(self):
        """Hoy son las 15:00. Devuelve (turnos que se ven, turnos que no se ven)."""
        ahora = timezone.make_aware(datetime(2026, 12, 15, 15, 0))

        def turno(dia, hora, vet=None, mascota=None, estado=Turno.Estado.PENDIENTE):
            return Turno.objects.create(
                mascota=mascota or self.mascota, veterinario=vet or self.vet, motivo='Control',
                fecha_hora=timezone.make_aware(datetime(2026, 12, dia, hora, 0)), estado=estado)

        otro_vet = Veterinario.objects.create(
            nombre='Sosa', apellido='Sosa', dni='41000002', matricula='MP-2')
        inactiva = Mascota.objects.create(raza=self.raza, nombre='Vieja', sexo='H', activa=False)
        a_las_18 = turno(15, 18)
        a_las_9 = turno(15, 9)
        del_otro_vet = turno(15, 12, vet=otro_vet)
        visibles = [a_las_9, del_otro_vet, a_las_18]                  # ordenados por hora
        ocultos = [
            turno(14, 20),                                            # de ayer
            turno(16, 9),                                             # de mañana
            turno(15, 10, estado=Turno.Estado.ATENDIDO),              # ya atendido
            turno(15, 11, mascota=inactiva),                          # mascota inactiva
        ]
        return ahora, visibles, ocultos

    def test_por_atender_el_administrador_ve_los_turnos_pendientes_del_dia_de_todos(self):
        ahora, visibles, _ = self._armar_el_dia()
        admin = Usuario.objects.create_superuser(username='admin', password='x')
        respuesta = self._por_atender(admin, ahora)
        self.assertEqual(list(respuesta.context['turnos']), visibles)

    def test_por_atender_el_veterinario_ve_los_turnos_del_dia_de_todos(self):
        ahora, visibles, _ = self._armar_el_dia()
        respuesta = self._por_atender(self.vet.user, ahora)
        self.assertEqual(list(respuesta.context['turnos']), visibles)

    def test_por_atender_no_muestra_otros_dias_ni_atendidos_ni_mascotas_inactivas(self):
        ahora, _, ocultos = self._armar_el_dia()
        admin = Usuario.objects.create_superuser(username='admin', password='x')
        mostrados = list(self._por_atender(admin, ahora).context['turnos'])
        for turno in ocultos:
            self.assertNotIn(turno, mostrados)

    def test_por_atender_el_personal_que_no_es_veterinario_no_ve_turnos(self):
        ahora, _, _ = self._armar_el_dia()
        respuesta = self._por_atender(self.usuario, ahora)             # 'recepcion'
        self.assertEqual(list(respuesta.context['turnos']), [])

    def test_por_atender_solo_ofrece_atender_cuando_ya_llego_la_hora(self):
        ahora, visibles, _ = self._armar_el_dia()
        admin = Usuario.objects.create_superuser(username='admin', password='x')
        respuesta = self._por_atender(admin, ahora)
        a_las_9, del_otro_vet, a_las_18 = visibles
        self.assertContains(respuesta, self._url_registrar(a_las_9))
        self.assertContains(respuesta, self._url_registrar(del_otro_vet))
        self.assertNotContains(respuesta, self._url_registrar(a_las_18))
        self.assertContains(respuesta, 'Todavía no es la hora', count=1)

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
