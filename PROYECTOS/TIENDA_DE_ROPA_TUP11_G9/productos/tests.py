from django.test import TestCase
from django.core.exceptions import ValidationError
from .models import Producto

class ProductoTest(TestCase):

    def setUp(self):
     self.producto = Producto.objects.create(
        nombre="Remera lisa",
        talle="M",
        precio="12000.00",
        stock=20,
     )

    def test_crear_producto_valido(self):
       self.assertEqual(self.producto.nombre, "Remera lisa")
       self.assertEqual(self.producto.stock, 20)
       self.assertEqual(Producto.objects.count(), 1)

    def test_precio_valido_pasa_la_validacion(self):
       producto = Producto(nombre="Jean", talle="L", precio="52000.00", stock=3)
       producto.full_clean()

    def test_precio_cero_es_rechazado(self):
       producto = Producto(nombre="Jean liso", talle="S", precio="0.00", stock=1)
       with self.assertRaises(ValidationError):
          producto.full_clean()

    def test_precio_negativo_es_rechazado(self):
       producto = Producto(nombre="Medias blancas", talle="S", precio="-10000.00", stock=1)
       with self.assertRaises(ValidationError):
          producto.full_clean()

    def test_str_muestra_nombre_y_talle(self):
       self.assertEqual(str(self.producto), "Remera lisa - talle M")

    





