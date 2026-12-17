from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from consultas.models import Consulta, Medicamento, Tratamiento, Vacuna, VacunaAplicada
from duenios.models import PersonaFisica, PersonaJuridica
from mascotas.models import Especie, Mascota, MascotaDuenio, Raza
from turnos.models import Turno
from veterinarios.models import Veterinario

User = get_user_model()


class HistoriaClinicaBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.personal = User.objects.create_user(username='11111111', password='x', is_staff=True)
        cls.usuario_duenio = User.objects.create_user(username='30111222', password='x')
        cls.duenio = PersonaFisica.objects.create(
            nombre='Carlos', apellido='Gómez', dni='30111222', cuit_cuil='20301112224',
            fecha_nacimiento=date(1985, 1, 1), user=cls.usuario_duenio,
        )
        raza = Raza.objects.create(especie=Especie.objects.create(nombre='Perro'), nombre='Labrador')
        cls.thor = Mascota.objects.create(nombre='Thor', raza=raza, sexo='M')
        MascotaDuenio.objects.create(mascota=cls.thor, duenio=cls.duenio, es_principal=True)
        cls.luna = Mascota.objects.create(nombre='Luna', raza=raza, sexo='H')
        cls.vet = Veterinario.objects.create(nombre='Laura', apellido='Benítez', dni='41000001', matricula='MP-1')
        cls.url = reverse('portal:historia_clinica', args=[cls.thor.pk])

    def consulta(self, mascota, dias, motivo, importe='1000'):
        turno = Turno.objects.create(
            mascota=mascota, veterinario=self.vet, motivo=motivo,
            fecha_hora=timezone.now() + timedelta(days=dias),
        )
        return Consulta.objects.create(turno=turno, diagnostico=f'Diagnóstico: {motivo}', importe=Decimal(importe))


class HistoriaClinicaPermisosTests(HistoriaClinicaBase):
    def test_exige_iniciar_sesion(self):
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse('accesos:login'), respuesta['Location'])

    def test_la_ven_el_personal_el_duenio_y_los_veterinarios(self):
        usuario_vet = User.objects.create_user(username='22222222', password='x')
        self.vet.user = usuario_vet
        self.vet.save()
        for usuario in (self.personal, self.usuario_duenio, usuario_vet):
            with self.subTest(usuario.username):
                self.client.force_login(usuario)
                self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_otro_usuario_registrado_no_la_ve(self):
        self.client.force_login(User.objects.create_user(username='33333333', password='x'))
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_mascota_inexistente_da_404(self):
        self.client.force_login(self.personal)
        self.assertEqual(self.client.get(reverse('portal:historia_clinica', args=[9999])).status_code, 404)


class HistoriaClinicaContenidoTests(HistoriaClinicaBase):
    def setUp(self):
        self.client.force_login(self.personal)

    def test_muestra_la_ficha_y_el_duenio(self):
        respuesta = self.client.get(self.url)
        for texto in ('Thor', 'Labrador', 'Gómez', 'DNI 30111222', 'Principal'):
            self.assertContains(respuesta, texto)
        self.assertContains(respuesta, 'todavía no tiene consultas')

    def test_muestra_solo_las_consultas_de_esa_mascota(self):
        consulta = self.consulta(self.thor, -10, 'Vacunación', '1500')
        self.consulta(self.luna, -5, 'Control de Luna')
        VacunaAplicada.objects.create(
            consulta=consulta, vacuna=Vacuna.objects.create(nombre='Antirrábica'),
            fecha_refuerzo=timezone.localdate() + timedelta(days=300),
        )
        Tratamiento.objects.create(
            consulta=consulta, medicamento=Medicamento.objects.create(nombre='Meloxicam'),
            dosis='1 por día', duracion_dias=5,
        )
        respuesta = self.client.get(self.url)
        for texto in ('Vacunación', 'Antirrábica', 'Meloxicam', 'Benítez', 'Vacunación al día'):
            self.assertContains(respuesta, texto)
        self.assertNotContains(respuesta, 'Control de Luna')
        self.assertEqual(respuesta.context['total_facturado'], Decimal('1500'))

    def test_marca_el_refuerzo_vencido(self):
        consulta = self.consulta(self.thor, -400, 'Vacunación')
        VacunaAplicada.objects.create(
            consulta=consulta, vacuna=Vacuna.objects.create(nombre='Antirrábica'),
            fecha_refuerzo=timezone.localdate() - timedelta(days=1),
        )
        self.assertContains(self.client.get(self.url), 'Refuerzo vencido')

    def test_muestra_el_proximo_turno_pendiente(self):
        Turno.objects.create(
            mascota=self.thor, veterinario=self.vet, motivo='Control anual',
            fecha_hora=timezone.now() + timedelta(days=3),
        )
        self.assertContains(self.client.get(self.url), 'Control anual')

    def test_duenio_organizacion_muestra_el_cuit(self):
        refugio = PersonaJuridica.objects.create(nombre='Refugio Patitas', cuit_cuil='30712345671')
        MascotaDuenio.objects.create(mascota=self.luna, duenio=refugio, es_principal=True)
        respuesta = self.client.get(reverse('portal:historia_clinica', args=[self.luna.pk]))
        self.assertContains(respuesta, 'Refugio Patitas')
        self.assertContains(respuesta, 'CUIT 30712345671')


class BotonHistoriaClinicaTests(HistoriaClinicaBase):
    """El botón abre en otra pestaña la historia de la mascota correcta."""

    def assert_boton(self, ruta):
        respuesta = self.client.get(ruta)
        self.assertContains(respuesta, f'href="{self.url}" target="_blank"')

    def test_en_la_ficha_del_duenio(self):
        self.client.force_login(self.personal)
        self.assert_boton(reverse('duenios:detalle', args=[self.duenio.pk]))

    def test_no_esta_en_el_listado_ni_en_el_detalle_de_turnos(self):
        turno = Turno.objects.create(
            mascota=self.thor, veterinario=self.vet, motivo='Control',
            fecha_hora=timezone.now() + timedelta(days=1),
        )
        self.client.force_login(self.personal)
        self.assertNotContains(self.client.get(reverse('turnos:lista')), self.url)
        self.assertNotContains(self.client.get(reverse('turnos:detalle', args=[turno.pk])), self.url)
