from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from mascotas.models import Especie, Mascota, Raza
from turnos.models import Turno

from .models import Veterinario

User = get_user_model()


class VeterinarioBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.laura = Veterinario.objects.create(nombre='Laura', apellido='Benitez', dni='41000100', matricula='MP-100')
        cls.pablo = Veterinario.objects.create(nombre='Pablo', apellido='Sosa', dni='41000200', matricula='MP-200')
        cls.personal = User.objects.create_user(username='recepcion', password='x', is_staff=True)
        cls.admin = User.objects.create_superuser(username='admin', password='x')

    def datos(self, **cambios):
        return {
            'nombre': 'Ana', 'apellido': 'Ruiz', 'dni': '41000300', 'matricula': 'MP-300',
            'especialidad': '', 'password': 'Clave-vet-2026', **cambios,
        }


class BusquedaTests(VeterinarioBase):
    def buscar(self, texto):
        self.client.force_login(self.personal)
        respuesta = self.client.get(reverse('veterinarios:lista'), {'q': texto})
        return list(respuesta.context['veterinarios'])

    def test_por_apellido(self):
        self.assertEqual(self.buscar('beni'), [self.laura])

    def test_por_matricula(self):
        self.assertEqual(self.buscar('mp-200'), [self.pablo])

    def test_sin_texto_muestra_todos(self):
        self.assertEqual(self.buscar(''), [self.laura, self.pablo])


class AltaYEdicionTests(VeterinarioBase):
    def test_el_administrador_puede_crear_y_editar(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('veterinarios:crear'), self.datos())
        self.assertTrue(Veterinario.objects.filter(matricula='MP-300').exists())
        self.client.post(reverse('veterinarios:editar', args=[self.laura.pk]),
                         self.datos(dni='41000100', matricula='MP-100', especialidad='Cirugía'))
        self.laura.refresh_from_db()
        self.assertEqual(self.laura.especialidad, 'Cirugía')

    def test_al_crear_un_veterinario_se_crea_su_cuenta_de_personal(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('veterinarios:crear'), self.datos())
        vet = Veterinario.objects.get(matricula='MP-300')
        self.assertEqual(vet.user.username, '41000300')
        self.assertTrue(vet.user.is_staff)
        self.assertFalse(vet.user.is_superuser)
        self.assertTrue(vet.user.check_password('Clave-vet-2026'))

    def test_no_se_repite_el_dni(self):
        self.client.force_login(self.admin)
        respuesta = self.client.post(reverse('veterinarios:crear'), self.datos(dni='41000100'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('dni', respuesta.context['form'].errors)
        self.assertEqual(Veterinario.objects.count(), 2)

    def test_la_recepcionista_puede_crear_y_editar(self):
        self.client.force_login(self.personal)
        lista = self.client.get(reverse('veterinarios:lista'))
        self.assertContains(lista, reverse('veterinarios:crear'))
        self.assertContains(lista, reverse('veterinarios:editar', args=[self.laura.pk]))
        respuesta = self.client.post(reverse('veterinarios:crear'), self.datos())
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(Veterinario.objects.count(), 3)

    def test_el_veterinario_no_puede_crear_ni_editar(self):
        self.client.force_login(self.laura.user)
        lista = self.client.get(reverse('veterinarios:lista'))
        self.assertNotContains(lista, reverse('veterinarios:crear'))
        self.assertEqual(self.client.post(reverse('veterinarios:crear'), self.datos()).status_code, 403)
        self.assertEqual(
            self.client.get(reverse('veterinarios:editar', args=[self.laura.pk])).status_code, 403)

    def test_no_se_repite_la_matricula_aunque_cambien_las_mayusculas(self):
        self.client.force_login(self.admin)
        respuesta = self.client.post(reverse('veterinarios:crear'), self.datos(matricula='mp-100'))
        self.assertContains(respuesta, 'Ya existe un veterinario con esa matrícula.')
        self.assertEqual(Veterinario.objects.count(), 2)


class TurnosDelVeterinarioTests(VeterinarioBase):
    def setUp(self):
        self.client.force_login(self.personal)
        raza = Raza.objects.create(especie=Especie.objects.create(nombre='Perro'), nombre='Mestizo')
        mascota = Mascota.objects.create(nombre='Thor', raza=raza, sexo='M')
        ahora = timezone.now()
        # Más de una página (20) para Laura y uno para Pablo.
        for dias in range(21):
            Turno.objects.create(mascota=mascota, veterinario=self.laura, motivo='Control',
                                 fecha_hora=ahora + timedelta(days=dias + 1))
        Turno.objects.create(mascota=mascota, veterinario=self.pablo, motivo='Vacuna',
                             fecha_hora=ahora + timedelta(days=1))
        self.url = f"{reverse('turnos:lista')}?veterinario={self.laura.pk}"

    def test_el_listado_enlaza_a_sus_turnos(self):
        self.assertContains(self.client.get(reverse('veterinarios:lista')), self.url)

    def test_al_pasar_de_pagina_siguen_siendo_solo_sus_turnos(self):
        primera = self.client.get(self.url)
        self.assertContains(primera, f'?veterinario={self.laura.pk}&amp;page=2')
        segunda = self.client.get(f'{self.url}&page=2')
        self.assertEqual([t.veterinario for t in segunda.context['turnos']], [self.laura])
