"""Pruebas automatizadas de modelos, servicios y vistas del módulo platos."""

from decimal import Decimal
from io import StringIO
from unittest.mock import patch
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse
from .models import OpcionPlato, Plato
from .servicios import eliminar_plato, menu_disponible, menu_para_mozo, platos_no_disponibles


class PlatoModelTests(TestCase):
    def crear_plato(self, precio):
        return Plato(
            nombre='Milanesa napolitana',
            categoria=Plato._meta.get_field('categoria').choices[0][0],
            descripcion='Con papas fritas',
            precio=precio,
            activo=True,
        )

    def test_precio_valido_pasa_validacion(self):
        plato = self.crear_plato(Decimal('8500.00'))
        plato.full_clean()

    def test_precio_cero_lanza_validation_error(self):
        plato = self.crear_plato(Decimal('0.00'))
        with self.assertRaises(ValidationError) as contexto:
            plato.full_clean()
        self.assertIn('precio', contexto.exception.message_dict)

    def test_precio_negativo_lanza_validation_error(self):
        plato = self.crear_plato(Decimal('-150.00'))
        with self.assertRaises(ValidationError) as contexto:
            plato.full_clean()
        self.assertIn('precio', contexto.exception.message_dict)

    def test_precio_no_numerico_lanza_validation_error(self):
        for valor_invalido in ['abc', Decimal('NaN')]:
            with self.subTest(precio=valor_invalido):
                plato = self.crear_plato(valor_invalido)
                with self.assertRaises(ValidationError) as contexto:
                    plato.full_clean()
                self.assertIn('precio', contexto.exception.message_dict)

    def test_clean_recorta_espacios_y_rechaza_nombre_vacio_o_no_texto(self):
        plato = self.crear_plato(Decimal('5000.00'))
        plato.nombre = '  Empanada criolla  '
        plato.clean()
        self.assertEqual(plato.nombre, 'Empanada criolla')

        plato.nombre = '   '
        with self.assertRaises(ValidationError) as contexto:
            plato.clean()
        self.assertIn('nombre', contexto.exception.message_dict)

        plato.nombre = 12345
        with self.assertRaises(ValidationError) as contexto_tipo:
            plato.clean()
        self.assertIn('nombre', contexto_tipo.exception.message_dict)


class PlatoServiciosTests(TestCase):
    def test_menu_disponible_excluye_inactivos_respeta_orden_y_omite_vacias(self):
        flan = Plato.objects.create(
            nombre='Flan casero',
            categoria='postres',
            precio=Decimal('3200.00'),
            activo=True,
        )
        vacio = Plato.objects.create(
            nombre='Vacío a la parrilla',
            categoria='parrilla',
            precio=Decimal('14500.00'),
            activo=True,
        )
        asado = Plato.objects.create(
            nombre='Asado de tira',
            categoria='parrilla',
            precio=Decimal('13800.00'),
            activo=True,
        )
        vitel_tone = Plato.objects.create(
            nombre='Vitel toné',
            categoria='platos_frios',
            precio=Decimal('7900.00'),
            activo=True,
        )
        Plato.objects.create(
            nombre='Chorizo bombón (sin stock)',
            categoria='parrilla',
            precio=Decimal('4500.00'),
            activo=False,
        )
        Plato.objects.create(
            nombre='Ensalada César (inactiva)',
            categoria='ensaladas',
            precio=Decimal('6200.00'),
            activo=False,
        )

        resultado = menu_disponible()

        self.assertEqual(
            resultado,
            [
                ('Platos fríos', [vitel_tone]),
                ('Parrilla', [asado, vacio]),
                ('Postres', [flan]),
            ],
        )

    def test_eliminar_plato_sin_pedidos_lo_elimina(self):
        plato = Plato.objects.create(
            nombre='Tortilla de papas',
            categoria='platos_calientes',
            precio=Decimal('6800.00'),
            activo=True,
        )

        eliminar_plato(plato)

        self.assertFalse(Plato.objects.filter(pk=plato.pk).exists())

    def test_eliminar_plato_con_pedidos_lanza_validation_error(self):
        plato = Plato.objects.create(
            nombre='Bife de chorizo',
            categoria='parrilla',
            precio=Decimal('15200.00'),
            activo=True,
        )

        with patch.object(
            Plato,
            'delete',
            side_effect=ProtectedError('protegido', []),
        ):
            with self.assertRaises(ValidationError) as contexto:
                eliminar_plato(plato)

        self.assertEqual(
            contexto.exception.messages,
            ['No se puede borrar el plato porque tiene pedidos. Marcalo como no disponible.'],
        )


class PlatoViewsTests(TestCase):
    def setUp(self):
        self.plato = Plato.objects.create(
            nombre='Ravioles de ricota',
            categoria='pastas',
            descripcion='Con salsa fileto',
            precio=Decimal('8900.50'),
            activo=True,
        )

    def test_vista_lista_muestra_platos_y_filtra_por_categoria(self):
        otro = Plato.objects.create(
            nombre='Tiramisú',
            categoria='postres',
            precio=Decimal('4100.00'),
            activo=False,
        )

        respuesta = self.client.get(reverse('platos:lista'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Ravioles de ricota')
        self.assertContains(respuesta, '8900,50')
        self.assertContains(respuesta, 'Tiramisú')

        respuesta_filtrada = self.client.get(
            reverse('platos:lista'),
            {'categoria': 'pastas'},
        )
        self.assertEqual(respuesta_filtrada.status_code, 200)
        self.assertContains(respuesta_filtrada, self.plato.nombre)
        self.assertNotContains(respuesta_filtrada, otro.nombre)

    def test_vista_detalle_muestra_ficha_del_plato(self):
        respuesta = self.client.get(
            reverse('platos:detalle', kwargs={'plato_id': self.plato.id})
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Ravioles de ricota')
        self.assertContains(respuesta, '8900,50')

    def test_vista_crear_valida_guarda_plato_y_redirige(self):
        datos = {
            'nombre': '  Ñoquis de papa  ',
            'categoria': 'pastas',
            'descripcion': 'Caseros',
            'precio': '7600.00',
            'activo': True,
        }
        respuesta = self.client.post(reverse('platos:crear'), data=datos)
        self.assertEqual(respuesta.status_code, 302)
        plato_creado = Plato.objects.get(nombre='Ñoquis de papa')
        self.assertEqual(plato_creado.precio, Decimal('7600.00'))

    def test_vista_crear_invalida_con_precio_cero_no_guarda(self):
        datos = {
            'nombre': 'Plato gratis',
            'categoria': 'platos_frios',
            'descripcion': '',
            'precio': '0.00',
            'activo': True,
        }
        respuesta = self.client.post(reverse('platos:crear'), data=datos)
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Plato.objects.filter(nombre='Plato gratis').exists())

    def test_vista_editar_actualiza_plato_existente(self):
        url = reverse('platos:editar', kwargs={'plato_id': self.plato.id})
        respuesta_get = self.client.get(url)
        self.assertEqual(respuesta_get.status_code, 200)

        datos = {
            'nombre': 'Ravioles de verdura',
            'categoria': 'pastas',
            'descripcion': 'Con crema',
            'precio': '9400.00',
            'activo': False,
        }
        respuesta_post = self.client.post(url, data=datos)
        self.assertEqual(respuesta_post.status_code, 302)

        self.plato.refresh_from_db()
        self.assertEqual(self.plato.nombre, 'Ravioles de verdura')
        self.assertEqual(self.plato.precio, Decimal('9400.00'))
        self.assertFalse(self.plato.activo)

    def test_vista_eliminar_confirma_y_borra_plato(self):
        url = reverse('platos:eliminar', kwargs={'plato_id': self.plato.id})
        respuesta_get = self.client.get(url)
        self.assertEqual(respuesta_get.status_code, 200)
        self.assertContains(respuesta_get, 'Ravioles de ricota')

        respuesta_post = self.client.post(url)
        self.assertEqual(respuesta_post.status_code, 302)
        self.assertFalse(Plato.objects.filter(pk=self.plato.id).exists())

    def test_plato_sin_precio_solo_se_puede_guardar_desactivado(self):
        datos = {
            'nombre': 'Plato con precio pendiente',
            'categoria': 'pastas',
            'precio': '',
            'activo': True,
        }
        respuesta = self.client.post(reverse('platos:crear'), datos)
        self.assertContains(respuesta, 'Ingresá un precio antes de activar el plato.')
        self.assertFalse(Plato.objects.filter(nombre=datos['nombre']).exists())

        datos['activo'] = False
        self.client.post(reverse('platos:crear'), datos)
        plato = Plato.objects.get(nombre=datos['nombre'])
        self.assertIsNone(plato.precio)
        self.client.post(reverse('platos:toggle_activo', args=[plato.pk]))
        plato.refresh_from_db()
        self.assertFalse(plato.activo)


class CargarDemoTests(TestCase):
    def test_carga_la_carta_con_los_precios_y_opciones_de_diciembre(self):
        call_command('cargar_demo', stdout=StringIO())

        florencia = Plato.objects.get(codigo_carta='florencia')
        self.assertTrue(florencia.activo)
        self.assertEqual(florencia.precio, Decimal('16000.00'))
        self.assertIn('aceite de oliva, jugo de limón, vino blanco y ajo', florencia.descripcion)
        self.assertTrue(florencia.opciones.filter(nombre='aceitunas negras', tipo='ingrediente', activa=True).exists())
        self.assertTrue(florencia.opciones.filter(tipo='cambio_verd', recargo=0).exists())
        hamburguesa = Plato.objects.get(codigo_carta='hamburguesa')
        self.assertEqual(hamburguesa.acompanamiento_incluido, 'Papas rústicas')
        self.assertEqual(
            list(hamburguesa.opciones.filter(tipo='variante').values_list('nombre', flat=True)),
            ['Sola', 'Con queso', 'Con jamón y queso', 'Completo'],
        )
        self.assertEqual(hamburguesa.opciones.get(habitual=True).nombre, 'Sola')
        self.assertEqual(hamburguesa.precio + hamburguesa.opciones.get(nombre='Con queso').recargo, Decimal('15500.00'))
        self.assertEqual(
            list(Plato.objects.get(codigo_carta='milanesa-napolitana').opciones.filter(tipo='variante').values_list('nombre', flat=True)),
            ['Pollo', 'Ternera'],
        )
        salsas = set(Plato.objects.filter(categoria='salsas').values_list('nombre', 'precio'))
        for pasta in Plato.objects.filter(categoria='pastas'):
            self.assertEqual(set(pasta.opciones.filter(tipo='salsa', activa=True).values_list('nombre', 'recargo')), salsas)
        self.assertFalse(Plato.objects.filter(categoria='salsas', activo=True).exists())
        self.assertEqual(Plato.objects.get(codigo_carta='rabas').categoria, 'platos_calientes')
        self.assertEqual(
            set(OpcionPlato.objects.filter(nombre='Dulce de leche').values_list('plato__codigo_carta', flat=True)),
            {'flan-casero', 'panqueques'},
        )
        self.assertEqual(
            set(OpcionPlato.objects.filter(nombre='Bocha de helado').values_list('plato__codigo_carta', flat=True)),
            {'panqueques', 'porcion-torta', 'ensalada-frutas'},
        )
        panqueques = Plato.objects.get(codigo_carta='panqueques')
        self.assertEqual(panqueques.precio + panqueques.opciones.get(nombre='Dulce de leche').recargo, Decimal('10500.00'))
        bebidas = Plato.objects.filter(categoria='bebidas', activo=True)
        self.assertEqual(bebidas.count(), 13)
        self.assertEqual(bebidas.get(codigo_carta='cafayate-torrontes-750').precio, Decimal('15000.00'))

    def test_segunda_carga_respeta_ediciones_y_platos_manuales(self):
        manual = Plato.objects.create(nombre='Flan casero', categoria='postres', precio=Decimal('2500.00'))
        call_command('cargar_demo', stdout=StringIO())
        cantidad = Plato.objects.count()
        cantidad_opciones = OpcionPlato.objects.count()
        florencia = Plato.objects.get(codigo_carta='florencia')
        florencia.nombre = 'Florencia de la casa'
        florencia.precio = Decimal('7400.00')
        florencia.activo = True
        florencia.save()
        opcion = florencia.opciones.get(nombre='aceitunas negras')
        opcion.activa = False
        opcion.save()
        bebida = Plato.objects.get(codigo_carta='coca-cola-original-354')
        bebida.precio = Decimal('4700.00')
        bebida.save(update_fields=['precio'])

        call_command('cargar_demo', stdout=StringIO())

        florencia.refresh_from_db()
        opcion.refresh_from_db()
        manual.refresh_from_db()
        bebida.refresh_from_db()
        self.assertEqual(Plato.objects.count(), cantidad)
        self.assertEqual(OpcionPlato.objects.count(), cantidad_opciones)
        self.assertEqual(florencia.nombre, 'Florencia de la casa')
        self.assertEqual(florencia.precio, Decimal('7400.00'))
        self.assertTrue(florencia.activo)
        self.assertFalse(opcion.activa)
        self.assertEqual(bebida.precio, Decimal('4700.00'))
        self.assertEqual(manual.precio, Decimal('2500.00'))
        self.assertIsNone(manual.codigo_carta)

    def test_completa_un_borrador_anterior_y_respeta_un_recargo_editado(self):
        hamburguesa = Plato.objects.create(
            codigo_carta='hamburguesa', nombre='Hamburguesa de la casa', categoria='sandwiches_calientes',
            acompanamiento_incluido='Papas rústicas', activo=False,
        )
        con_queso = OpcionPlato.objects.create(
            plato=hamburguesa, nombre='Con queso', tipo='variante', recargo=Decimal('2000.00'), activa=False,
        )
        pendiente = OpcionPlato.objects.create(plato=hamburguesa, nombre='Completo', tipo='variante')

        call_command('cargar_demo', completar_pendientes=True, stdout=StringIO())
        hamburguesa.refresh_from_db()
        con_queso.refresh_from_db()
        pendiente.refresh_from_db()
        self.assertEqual(hamburguesa.nombre, 'Hamburguesa de la casa')
        self.assertEqual(hamburguesa.precio, Decimal('14000.00'))
        self.assertTrue(hamburguesa.activo)
        self.assertEqual(con_queso.recargo, Decimal('2000.00'))
        self.assertFalse(con_queso.activa)
        self.assertEqual(pendiente.recargo, Decimal('5500.00'))
        self.assertTrue(pendiente.activa)


class DisponibleDesdeLaListaTest(TestCase):
    def setUp(self):
        self.plato = Plato.objects.create(
            nombre='Ravioles de ricota',
            categoria='pastas',
            precio=Decimal('8900.00'),
            activo=True,
        )

    def test_la_lista_muestra_el_interruptor(self):
        respuesta = self.client.get(reverse('platos:lista'))
        self.assertContains(respuesta, 'role="switch"')
        self.assertContains(respuesta, 'aria-checked="true"')
        self.assertContains(respuesta, 'Disponible')

    def test_pausar_vuelve_a_la_misma_fila_de_la_lista(self):
        siguiente = f"{reverse('platos:lista')}?categoria=pastas#plato-{self.plato.pk}"
        respuesta = self.client.post(
            reverse('platos:toggle_activo', args=[self.plato.pk]), {'siguiente': siguiente},
        )
        self.assertRedirects(respuesta, siguiente, fetch_redirect_response=False)
        self.plato.refresh_from_db()
        self.assertFalse(self.plato.activo)
        lista = self.client.get(reverse('platos:lista'))
        self.assertContains(lista, 'No disponible')
        self.assertContains(lista, 'platos-fila-pausada')
        self.assertContains(lista, 'aria-checked="false"')

    def test_un_sitio_externo_vuelve_a_la_lista(self):
        respuesta = self.client.post(
            reverse('platos:toggle_activo', args=[self.plato.pk]), {'siguiente': 'https://otro-sitio.com/'},
        )
        self.assertRedirects(respuesta, reverse('platos:lista'), fetch_redirect_response=False)

    def test_menu_para_mozo_incluye_los_pausados(self):
        Plato.objects.create(nombre='Flan casero', categoria='postres', precio=Decimal('3000.00'), activo=False)
        nombres_mozo = [p.nombre for _, platos in menu_para_mozo() for p in platos]
        nombres_carta = [p.nombre for _, platos in menu_disponible() for p in platos]
        self.assertIn('Flan casero', nombres_mozo)
        self.assertNotIn('Flan casero', nombres_carta)
        self.assertEqual(platos_no_disponibles(), ['Flan casero'])
