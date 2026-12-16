"""Qué puede ver y hacer cada tipo de usuario: dueño, personal y superusuario."""
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from duenios.models import PersonaFisica
from mascotas.models import Especie, Mascota, MascotaDuenio, Raza
from turnos.models import Turno
from veterinarios.models import Veterinario

User = get_user_model()


class PermisosBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        raza = Raza.objects.create(especie=Especie.objects.create(nombre='Perro'), nombre='Mestizo')
        cls.vet = Veterinario.objects.create(nombre='Laura', apellido='Benítez', dni='41000001', matricula='MP-1')
        cls.horario = (timezone.localtime() + timedelta(days=3)).replace(hour=10, minute=0, second=0, microsecond=0)
        if cls.horario.weekday() == 6:  # los domingos no se atiende
            cls.horario += timedelta(days=1)

        def duenio(dni, cuit, nombre_mascota, hora):
            usuario = User.objects.create_user(username=dni, password='x')
            persona = PersonaFisica.objects.create(
                nombre='N', apellido='A', dni=dni, cuit_cuil=cuit,
                fecha_nacimiento=date(1990, 1, 1), user=usuario,
            )
            mascota = Mascota.objects.create(nombre=nombre_mascota, raza=raza, sexo='M')
            MascotaDuenio.objects.create(mascota=mascota, duenio=persona, es_principal=True)
            turno = Turno.objects.create(
                mascota=mascota, veterinario=cls.vet, motivo=f'Control de {nombre_mascota}',
                fecha_hora=cls.horario.replace(hour=hora),
            )
            return usuario, mascota, turno

        cls.duenio, cls.mia, cls.mi_turno = duenio('30111222', '20301112224', 'Thor', 10)
        _, cls.ajena, cls.turno_ajeno = duenio('28333444', '27283334445', 'Luna', 11)
        cls.personal = User.objects.create_user(username='recepcion', password='x', is_staff=True)
        cls.admin = User.objects.create_superuser(username='admin', password='x')

    GESTION = ['duenios:lista', 'duenios:crear_fisica', 'mascotas:especie_crear',
               'mascotas:raza_crear', 'consultas:lista', 'veterinarios:lista']


class DuenioTests(PermisosBase):
    AVISO = 'Tu cuenta todavía no está vinculada'

    def setUp(self):
        self.client.force_login(self.duenio)

    def test_no_entra_a_las_pantallas_de_gestion(self):
        for nombre in self.GESTION:
            with self.subTest(nombre):
                self.assertEqual(self.client.get(reverse(nombre)).status_code, 403)
        self.assertEqual(self.client.post(reverse('mascotas:especie_crear'), {'nombre': 'Ave'}).status_code, 403)
        self.assertFalse(Especie.objects.filter(nombre='Ave').exists())

    def test_ve_solo_sus_turnos(self):
        respuesta = self.client.get(reverse('turnos:lista'))
        self.assertEqual(list(respuesta.context['turnos']), [self.mi_turno])
        self.assertEqual(self.client.get(reverse('turnos:detalle', args=[self.turno_ajeno.pk])).status_code, 404)

    def test_no_puede_cancelar_un_turno_ajeno(self):
        respuesta = self.client.post(reverse('turnos:cancelar', args=[self.turno_ajeno.pk]))
        self.assertEqual(respuesta.status_code, 404)
        self.turno_ajeno.refresh_from_db()
        self.assertEqual(self.turno_ajeno.estado, Turno.Estado.PENDIENTE)

    def test_la_agenda_no_muestra_turnos_de_otros(self):
        respuesta = self.client.get(reverse('turnos:agenda'), {
            'veterinario': self.vet.pk, 'fecha': self.horario.date().isoformat(),
        })
        self.assertContains(respuesta, 'Control de Thor')
        self.assertNotContains(respuesta, 'Control de Luna')

    def test_solo_puede_sacar_turno_para_sus_mascotas(self):
        url = reverse('turnos:reservar')
        datos = {'veterinario': self.vet.pk, 'motivo': 'Vacuna',
                 'fecha_hora': self.horario.replace(hour=15).strftime('%Y-%m-%dT%H:%M')}
        mascotas = self.client.get(url, datos).context['form'].fields['mascota'].queryset
        self.assertEqual(list(mascotas), [self.mia])
        self.client.post(url, {**datos, 'mascota': self.ajena.pk})
        self.assertEqual(Turno.objects.count(), 2)
        self.client.post(url, {**datos, 'mascota': self.mia.pk})
        self.assertEqual(Turno.objects.count(), 3)

    def test_mis_mascotas_muestra_solo_las_suyas(self):
        respuesta = self.client.get(reverse('portal:mis_mascotas'))
        self.assertEqual(list(respuesta.context['mascotas']), [self.mia])

    def test_el_menu_y_el_inicio_muestran_solo_lo_suyo(self):
        respuesta = self.client.get(reverse('home'))
        for texto in ('Mis mascotas', 'Sacar turno', 'Mis turnos'):
            self.assertContains(respuesta, texto)
        for oculto in (reverse('duenios:lista'), reverse('mascotas:raza_lista'),
                       reverse('consultas:lista'), '/admin/', 'Dueños activos'):
            self.assertNotContains(respuesta, oculto)

    def test_en_su_turno_no_ve_el_boton_de_registrar_consulta(self):
        Turno.objects.filter(pk=self.mi_turno.pk).update(fecha_hora=timezone.now() - timedelta(hours=1))
        respuesta = self.client.get(reverse('turnos:detalle', args=[self.mi_turno.pk]))
        self.assertNotContains(respuesta, reverse('consultas:registrar', args=[self.mi_turno.pk]))

    def test_cuenta_sin_ficha_no_ve_ninguna_mascota(self):
        self.client.force_login(User.objects.create_user(username='40999888', password='x'))
        respuesta = self.client.get(reverse('portal:mis_mascotas'))
        self.assertEqual(list(respuesta.context['mascotas']), [])

    def test_cuenta_sin_ficha_ve_el_aviso_en_sus_pantallas(self):
        self.client.force_login(User.objects.create_user(username='40999888', password='x'))
        for nombre in ('home', 'portal:mis_mascotas', 'turnos:agenda', 'turnos:lista'):
            with self.subTest(nombre):
                self.assertContains(self.client.get(reverse(nombre)), self.AVISO)

    def test_con_ficha_no_ve_el_aviso(self):
        self.assertNotContains(self.client.get(reverse('home')), self.AVISO)


class PersonalTests(PermisosBase):
    def setUp(self):
        self.client.force_login(self.personal)

    def test_entra_a_la_gestion_y_ve_todos_los_turnos(self):
        for nombre in self.GESTION:
            with self.subTest(nombre):
                self.assertEqual(self.client.get(reverse(nombre)).status_code, 200)
        self.assertEqual(len(self.client.get(reverse('turnos:lista')).context['turnos']), 2)

    def test_el_personal_no_ve_el_aviso_de_cuenta_sin_ficha(self):
        self.assertNotContains(self.client.get(reverse('home')), 'Tu cuenta todavía no está vinculada')

    def test_ve_el_listado_de_veterinarios(self):
        self.assertContains(self.client.get(reverse('veterinarios:lista')), 'MP-1')

    def test_no_entra_al_admin(self):
        self.assertEqual(self.client.get('/admin/').status_code, 302)
        self.assertNotContains(self.client.get(reverse('home')), 'href="/admin/"')

    def test_en_un_turno_para_atender_ve_el_boton_de_registrar_consulta(self):
        Turno.objects.filter(pk=self.mi_turno.pk).update(fecha_hora=timezone.now() - timedelta(hours=1))
        respuesta = self.client.get(reverse('turnos:detalle', args=[self.mi_turno.pk]))
        self.assertContains(respuesta, reverse('consultas:registrar', args=[self.mi_turno.pk]))


class AdminYAnonimoTests(PermisosBase):
    def test_el_superusuario_entra_al_admin(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get('/admin/').status_code, 200)
        self.assertContains(self.client.get(reverse('home')), 'href="/admin/"')

    def test_sin_sesion_va_al_login(self):
        for nombre in self.GESTION + ['turnos:lista', 'portal:mis_mascotas']:
            with self.subTest(nombre):
                respuesta = self.client.get(reverse(nombre))
                self.assertEqual(respuesta.status_code, 302)
                self.assertIn(reverse('accesos:login'), respuesta['Location'])
