from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .models import Cliente


def crear_cliente(**datos):
    valores = {'nombre': 'Ana', 'apellido': 'García', 'dni': '30111222', 'telefono': '221 555-1234'}
    valores.update(datos)
    cliente = Cliente(**valores)
    cliente.full_clean()
    cliente.save()
    return cliente


class ClienteModeloTests(TestCase):
    """Validaciones del modelo Cliente (caso válido y casos inválidos)."""

    def test_cliente_valido_se_guarda(self):
        cliente = crear_cliente()
        self.assertEqual(Cliente.objects.count(), 1)
        self.assertEqual(str(cliente), 'García, Ana (DNI 30111222)')

    def test_normaliza_nombre_y_apellido(self):
        cliente = crear_cliente(nombre='  ana maría ', apellido='garcía')
        self.assertEqual(cliente.nombre_completo, 'Ana María García')

    def test_dni_con_letras_es_invalido(self):
        with self.assertRaises(ValidationError) as error:
            crear_cliente(dni='30A11222')
        self.assertIn('dni', error.exception.message_dict)

    def test_dni_corto_es_invalido(self):
        with self.assertRaises(ValidationError):
            crear_cliente(dni='12345')

    def test_dni_repetido_es_invalido(self):
        crear_cliente()
        with self.assertRaises(ValidationError) as error:
            crear_cliente(nombre='Otra', apellido='Persona')
        self.assertIn('dni', error.exception.message_dict)

    def test_telefono_invalido(self):
        with self.assertRaises(ValidationError) as error:
            crear_cliente(telefono='123')
        self.assertIn('telefono', error.exception.message_dict)

    def test_nombre_con_numeros_es_invalido(self):
        with self.assertRaises(ValidationError) as error:
            crear_cliente(nombre='Ana2')
        self.assertIn('nombre', error.exception.message_dict)


class ClienteVistasTests(TestCase):
    """CRUD por la web."""

    def setUp(self):
        self.usuario = User.objects.create_user('recepcion', password='clave-de-prueba-123')

    def test_listado_requiere_login(self):
        respuesta = self.client.get(reverse('clientes:lista'))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse('login'), respuesta.url)

    def test_alta_desde_formulario(self):
        self.client.force_login(self.usuario)
        respuesta = self.client.post(reverse('clientes:crear'), {
            'nombre': 'Bruno', 'apellido': 'López', 'dni': '32123456',
            'telefono': '221 444-1002', 'email': '',
        })
        cliente = Cliente.objects.get(dni='32123456')
        self.assertRedirects(respuesta, reverse('clientes:detalle', args=[cliente.pk]))

    def test_alta_invalida_muestra_errores(self):
        self.client.force_login(self.usuario)
        respuesta = self.client.post(reverse('clientes:crear'), {
            'nombre': 'Bruno', 'apellido': 'López', 'dni': 'abc', 'telefono': '1',
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Cliente.objects.exists())
        self.assertContains(respuesta, 'El DNI debe tener 7 u 8 dígitos')

    def test_buscar_por_apellido(self):
        crear_cliente()
        crear_cliente(nombre='Bruno', apellido='López', dni='32123456')
        self.client.force_login(self.usuario)
        respuesta = self.client.get(reverse('clientes:lista'), {'q': 'lóp'})
        self.assertContains(respuesta, 'López')
        self.assertNotContains(respuesta, 'García')

    def test_modificar_y_eliminar(self):
        cliente = crear_cliente()
        self.client.force_login(self.usuario)
        self.client.post(reverse('clientes:editar', args=[cliente.pk]), {
            'nombre': 'Ana', 'apellido': 'Gómez', 'dni': '30111222', 'telefono': '221 555-1234',
        })
        cliente.refresh_from_db()
        self.assertEqual(cliente.apellido, 'Gómez')
        self.client.post(reverse('clientes:eliminar', args=[cliente.pk]))
        self.assertFalse(Cliente.objects.exists())
