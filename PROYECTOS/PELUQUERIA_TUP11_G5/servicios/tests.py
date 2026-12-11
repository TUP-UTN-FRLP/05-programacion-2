from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .models import Estilista, Servicio


def crear_servicio(**datos):
    valores = {'nombre': 'Corte de dama', 'duracion': 45, 'precio': Decimal('9500')}
    valores.update(datos)
    servicio = Servicio(**valores)
    servicio.full_clean()
    servicio.save()
    return servicio


def crear_estilista(*servicios, **datos):
    valores = {'nombre': 'Laura', 'apellido': 'Méndez', 'telefono': '221 555-0101'}
    valores.update(datos)
    estilista = Estilista(**valores)
    estilista.full_clean()
    estilista.save()
    estilista.servicios.add(*servicios)
    return estilista


class ServicioModeloTests(TestCase):

    def test_servicio_valido(self):
        servicio = crear_servicio()
        self.assertEqual(str(servicio), 'Corte de dama (45 min - $9500)')

    def test_precio_cero_es_invalido(self):
        with self.assertRaises(ValidationError) as error:
            crear_servicio(precio=Decimal('0'))
        self.assertIn('precio', error.exception.message_dict)

    def test_duracion_fuera_de_rango_es_invalida(self):
        with self.assertRaises(ValidationError):
            crear_servicio(duracion=5)
        with self.assertRaises(ValidationError):
            crear_servicio(nombre='Otro', duracion=300)

    def test_nombre_repetido_es_invalido(self):
        crear_servicio()
        with self.assertRaises(ValidationError):
            crear_servicio()


class EstilistaModeloTests(TestCase):

    def test_estilista_realiza_sus_servicios(self):
        corte = crear_servicio()
        color = crear_servicio(nombre='Coloración', duracion=90)
        estilista = crear_estilista(corte)
        self.assertTrue(estilista.realiza(corte))
        self.assertFalse(estilista.realiza(color))
        self.assertEqual(list(corte.estilistas.all()), [estilista])

    def test_telefono_invalido(self):
        with self.assertRaises(ValidationError):
            crear_estilista(telefono='abc')


class ServicioVistasTests(TestCase):

    def test_catalogo_es_publico(self):
        crear_servicio()
        respuesta = self.client.get(reverse('servicios:lista'))
        self.assertContains(respuesta, 'Corte de dama')

    def test_alta_requiere_login(self):
        respuesta = self.client.get(reverse('servicios:crear'))
        self.assertEqual(respuesta.status_code, 302)

    def test_alta_de_estilista_con_servicios(self):
        corte = crear_servicio()
        self.client.force_login(User.objects.create_user('recepcion', password='clave-de-prueba-123'))
        respuesta = self.client.post(reverse('servicios:estilista_crear'), {
            'nombre': 'Martín', 'apellido': 'Ríos', 'telefono': '221 555-0102',
            'servicios': [corte.pk], 'activo': 'on',
        })
        self.assertRedirects(respuesta, reverse('servicios:estilistas'))
        self.assertTrue(Estilista.objects.get(apellido='Ríos').realiza(corte))
