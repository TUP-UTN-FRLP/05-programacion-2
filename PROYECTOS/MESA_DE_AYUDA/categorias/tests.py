from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from usuarios import servicios as servicios_usuarios
from usuarios.models import Rol

from .models import Categoria


class CategoriaModeloTests(TestCase):
    def test_categoria_valida(self):
        categoria = Categoria(nombre="Redes", prioridad=Categoria.PRIORIDAD_ALTA)
        categoria.full_clean()
        categoria.save()
        self.assertEqual(str(categoria), "Redes (prioridad alta)")

    def test_prioridad_fuera_de_rango_es_invalida(self):
        with self.assertRaises(ValidationError) as ctx:
            Categoria(nombre="Redes", prioridad=7).full_clean()
        self.assertIn("prioridad", ctx.exception.message_dict)

    def test_nombre_obligatorio(self):
        with self.assertRaises(ValidationError) as ctx:
            Categoria(nombre="  ", prioridad=2).full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_nombre_repetido_es_invalido(self):
        Categoria.objects.create(nombre="Hardware", prioridad=2)
        with self.assertRaises(ValidationError):
            Categoria(nombre="Hardware", prioridad=3).full_clean()

    def test_ordena_por_prioridad(self):
        Categoria.objects.create(nombre="Consultas", prioridad=3)
        Categoria.objects.create(nombre="Caída de servidor", prioridad=1)
        self.assertEqual(Categoria.objects.first().nombre, "Caída de servidor")


class CategoriaVistasTests(TestCase):
    """Las categorías las administra el personal de soporte."""

    def setUp(self):
        servicios_usuarios.crear_usuario(nombre="Laura Sosa", legajo="20001", email="laura@soporte.com",
                                         rol=Rol.objects.get_or_create(nombre="Soporte", defaults={"interno": True})[0],
                                         clave="Clave.Segura2026")
        self.client.login(username="20001", password="Clave.Segura2026")

    def test_crud_basico(self):
        self.client.post(reverse("categorias:alta"), {"nombre": "Software", "prioridad": 2})
        categoria = Categoria.objects.get(nombre="Software")

        respuesta = self.client.get(reverse("categorias:detalle", args=[categoria.pk]))
        self.assertContains(respuesta, "Software")

        self.client.post(
            reverse("categorias:editar", args=[categoria.pk]),
            {"nombre": "Software", "prioridad": 1},
        )
        categoria.refresh_from_db()
        self.assertEqual(categoria.prioridad, 1)

        self.client.post(reverse("categorias:baja", args=[categoria.pk]))
        self.assertFalse(Categoria.objects.exists())
