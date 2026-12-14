from django.core.exceptions import ValidationError
from django.test import TestCase

from .models import Cliente


class ClienteTests(TestCase):
    def test_cliente_valido(self):
        c = Cliente(nombre="Ana Gomez", dni="12345678", email="ana@gmail.com")
        c.full_clean()

    def test_dni_con_letras_es_invalido(self):
        c = Cliente(nombre="Ana Gmez",dni="123B56a8", email="ana@gmail.com")
        with self.assertRaises(ValidationError):
            c.full_clean()

    def test_dni_corto_es_invalido(self):
        c = Cliente(nombre="Ana Gomez", dni="1234", email="ana@gmail.com")
        with self.assertRaises(ValidationError):
            c.full_clean()

    def test_nombre_vacio_es_invalido(self):
        c = Cliente(nombre= "  ", dni="12345678", email="ana@gmail.com")
        with self.assertRaises(ValidationError):
            c.full_clean()

    def test_dni_repetido_es_invalido(self):
        Cliente.objects.create(nombre="Ana Gomez", dni="12345678", email="ana@gmail.com")
        otro = Cliente(nombre="Matias Perez", dni="12345678", email="matias@gmail.com")
        with self.assertRaises(ValidationError):
            otro.full_clean()                        
