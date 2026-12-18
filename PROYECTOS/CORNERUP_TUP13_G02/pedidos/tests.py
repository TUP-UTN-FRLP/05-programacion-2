from decimal import Decimal
from io import StringIO
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from mesas.models import Mesa
from mesas.servicios import eliminar_mesa, liberar_mesa, ubicar_clientes
from platos.models import OpcionPlato, Plato
import platos.servicios as _servicios_platos

from .models import Pedido
from .servicios import avanzar_estado, crear_pedidos, cuenta_de_la_mesa


PLATOS_MUESTRA_PAUSADOS = hasattr(_servicios_platos, 'menu_para_mozo')


class DatosDePrueba(TestCase):

    def setUp(self):
        self.mesa = Mesa.objects.create(numero=1, capacidad=4)
        ubicar_clientes(self.mesa, 2)
        self.mesa_sin_clientes = Mesa.objects.create(numero=2, capacidad=4)
        self.mesa_cerrada = Mesa.objects.create(numero=3, capacidad=4, abierta=False)
        self.ravioles = Plato.objects.create(
            nombre='Ravioles', categoria='pastas', precio=Decimal('5000.00')
        )
        self.flan = Plato.objects.create(
            nombre='Flan', categoria='postres', precio=Decimal('2500.00')
        )
        self.no_disponible = Plato.objects.create(
            nombre='Locro', categoria='platos_calientes', precio=Decimal('6000.00'), activo=False
        )

    def post_carta(self, anterior, accion, **datos):
        url = reverse('pedidos:crear') + f'?mesa={self.mesa.pk}'
        return self.client.post(url, {'borrador': anterior.context['token'], 'accion': accion, **datos})


class PedidoModeloTest(DatosDePrueba):

    def test_cantidad_valida(self):
        pedido = Pedido(mesa=self.mesa, plato=self.ravioles, cantidad=2)
        pedido.full_clean()

    def test_cantidad_cero_es_invalida(self):
        pedido = Pedido(mesa=self.mesa, plato=self.ravioles, cantidad=0)
        with self.assertRaises(ValidationError):
            pedido.full_clean()


class CrearPedidosTest(DatosDePrueba):

    def test_crea_un_pedido_por_plato(self):
        pedidos = crear_pedidos(self.mesa, {self.ravioles.pk: 2, self.flan.pk: 1})
        self.assertEqual(len(pedidos), 2)
        self.assertEqual(Pedido.objects.count(), 2)
        self.assertTrue(all(p.estado == Pedido.Estado.PENDIENTE for p in pedidos))

    def test_ignora_platos_con_cantidad_cero(self):
        crear_pedidos(self.mesa, {self.ravioles.pk: 2, self.flan.pk: 0})
        self.assertEqual(Pedido.objects.count(), 1)

    def test_mesa_cerrada_no_recibe_pedidos(self):
        with self.assertRaises(ValidationError):
            crear_pedidos(self.mesa_cerrada, {self.ravioles.pk: 1})
        self.assertEqual(Pedido.objects.count(), 0)

    def test_mesa_sin_clientes_no_recibe_pedidos(self):
        with self.assertRaises(ValidationError):
            crear_pedidos(self.mesa_sin_clientes, {self.ravioles.pk: 1})
        self.assertEqual(Pedido.objects.count(), 0)

    def test_plato_no_disponible(self):
        with self.assertRaises(ValidationError):
            crear_pedidos(self.mesa, {self.ravioles.pk: 1, self.no_disponible.pk: 1})
        self.assertEqual(Pedido.objects.count(), 0)

    def test_sin_ningun_plato(self):
        with self.assertRaises(ValidationError):
            crear_pedidos(self.mesa, {self.ravioles.pk: 0, self.flan.pk: 0})
        self.assertEqual(Pedido.objects.count(), 0)

    def test_cantidad_negativa(self):
        with self.assertRaises(ValidationError):
            crear_pedidos(self.mesa, {self.ravioles.pk: -1})
        self.assertEqual(Pedido.objects.count(), 0)


class AvanzarEstadoTest(DatosDePrueba):

    def setUp(self):
        super().setUp()
        self.pedido = crear_pedidos(self.mesa, {self.ravioles.pk: 1})[0]

    def test_avanza_en_orden(self):
        avanzar_estado(self.pedido)
        self.assertEqual(self.pedido.estado, Pedido.Estado.EN_PREPARACION)
        avanzar_estado(self.pedido)
        self.assertEqual(self.pedido.estado, Pedido.Estado.LISTO)
        avanzar_estado(self.pedido)
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.estado, Pedido.Estado.ENTREGADO)

    def test_pedido_entregado_no_avanza(self):
        for _ in range(3):
            avanzar_estado(self.pedido)
        with self.assertRaises(ValidationError):
            avanzar_estado(self.pedido)


class PedidoVistaTest(DatosDePrueba):

    def test_crear_muestra_el_menu(self):
        respuesta = self.client.get(reverse('pedidos:crear') + f'?mesa={self.mesa.pk}')
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Pedido · Mesa 1')
        self.assertContains(respuesta, 'Ravioles')
        # Locro está pausado: aparece en gris (si Platos ya lo ofrece), sin botón para agregarlo.
        if PLATOS_MUESTRA_PAUSADOS:
            self.assertContains(respuesta, 'Locro')
        else:
            self.assertNotContains(respuesta, 'Locro')
        self.assertNotContains(respuesta, f'value="habitual:{self.no_disponible.pk}"')
        self.assertNotContains(respuesta, f'value="personalizar:{self.no_disponible.pk}"')

    def test_crear_con_mesa_sin_clientes_avisa(self):
        respuesta = self.client.get(reverse('pedidos:crear') + f'?mesa={self.mesa_sin_clientes.pk}')
        self.assertContains(respuesta, 'Primero ubicá a los clientes')

    def test_post_crea_pedidos_y_vuelve_al_salon(self):
        carta = self.client.get(reverse('pedidos:crear') + f'?mesa={self.mesa.pk}')
        pedido = self.post_carta(carta, f'agregar:{self.ravioles.pk}', cantidad=2)
        pedido = self.post_carta(pedido, f'habitual:{self.flan.pk}')
        resumen = self.post_carta(pedido, 'revisar')
        respuesta = self.post_carta(resumen, 'confirmar')
        self.assertRedirects(respuesta, reverse('mesas:plano'))
        self.assertEqual(Pedido.objects.count(), 2)

    def test_lista_no_muestra_entregados(self):
        pedido = crear_pedidos(self.mesa, {self.ravioles.pk: 1})[0]
        for _ in range(3):
            avanzar_estado(pedido)
        respuesta = self.client.get(reverse('pedidos:lista'))
        self.assertNotContains(respuesta, 'Ravioles')

    def test_filtro_entregados_muestra_el_historial(self):
        pedido = crear_pedidos(self.mesa, {self.ravioles.pk: 1})[0]
        for _ in range(3):
            avanzar_estado(pedido)
        respuesta = self.client.get(reverse('pedidos:lista') + '?estado=entregado')
        self.assertContains(respuesta, 'Ravioles')

    def test_avanzar_por_post_cambia_el_estado(self):
        pedido = crear_pedidos(self.mesa, {self.ravioles.pk: 1})[0]
        respuesta = self.client.post(reverse('pedidos:avanzar', args=[pedido.pk]), {'desde': 'pendiente'})
        self.assertRedirects(respuesta, reverse('pedidos:lista'))
        pedido.refresh_from_db()
        self.assertEqual(pedido.estado, Pedido.Estado.EN_PREPARACION)

    def test_detalle_de_pedido_anterior_muestra_precio_historico_no_registrado(self):
        pedido = Pedido.objects.create(mesa=self.mesa, plato=self.ravioles, cantidad=1)
        respuesta = self.client.get(reverse('pedidos:detalle', args=[pedido.pk]))
        self.assertContains(respuesta, 'Precio histórico no registrado')
        self.assertNotContains(respuesta, '$ 5.000')


class EliminarMesaConPedidosTest(DatosDePrueba):

    def test_no_se_puede_eliminar_una_mesa_con_pedidos(self):
        crear_pedidos(self.mesa, {self.ravioles.pk: 1})
        self.mesa.personas = 0
        self.mesa.save()
        with self.assertRaises(ValidationError):
            eliminar_mesa(self.mesa)
        self.assertTrue(Mesa.objects.filter(pk=self.mesa.pk).exists())


class PlatoDesactivadoTest(DatosDePrueba):

    def test_servicio_nombra_el_plato_no_disponible(self):
        with self.assertRaisesMessage(ValidationError, 'Ya no está disponible: Locro'):
            crear_pedidos(self.mesa, {self.ravioles.pk: 1, self.no_disponible.pk: 1})
        self.assertEqual(Pedido.objects.count(), 0)

    def test_plato_desactivado_despues_de_abrir_el_formulario(self):
        carta = self.client.get(reverse('pedidos:crear') + f'?mesa={self.mesa.pk}')
        pedido = self.post_carta(carta, f'habitual:{self.ravioles.pk}')
        pedido = self.post_carta(pedido, f'agregar:{self.flan.pk}', cantidad=2)
        resumen = self.post_carta(pedido, 'revisar')
        self.flan.activo = False
        self.flan.save()
        respuesta = self.post_carta(resumen, 'confirmar')
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Ya no está disponible: Flan')
        self.assertEqual(Pedido.objects.count(), 0)


class DobleEnvioTest(DatosDePrueba):

    def setUp(self):
        super().setUp()
        self.pedido = crear_pedidos(self.mesa, {self.ravioles.pk: 1})[0]

    def test_servicio_rechaza_un_estado_de_partida_viejo(self):
        avanzar_estado(self.pedido, desde=Pedido.Estado.PENDIENTE)
        with self.assertRaises(ValidationError):
            avanzar_estado(self.pedido, desde=Pedido.Estado.PENDIENTE)
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.estado, Pedido.Estado.EN_PREPARACION)

    def test_doble_envio_de_avanzar_no_saltea_estados(self):
        url = reverse('pedidos:avanzar', args=[self.pedido.pk])
        self.client.post(url, {'desde': 'pendiente'})
        respuesta = self.client.post(url, {'desde': 'pendiente'}, follow=True)
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.estado, Pedido.Estado.EN_PREPARACION)
        self.assertContains(respuesta, 'ya está en')


class CartaPersonalizadaTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.mesa = Mesa.objects.create(numero=4, capacidad=4)
        ubicar_clientes(cls.mesa, 2)
        cls.florencia = Plato.objects.create(
            nombre='Florencia', categoria='ensaladas_especiales', precio=Decimal('7000.00'),
        )
        cls.aceitunas = OpcionPlato.objects.create(
            plato=cls.florencia, tipo=OpcionPlato.Tipo.INGREDIENTE,
            nombre='aceitunas negras', recargo=0, activa=True,
        )
        cls.hamburguesa = Plato.objects.create(
            nombre='Hamburguesa', categoria='sandwiches_calientes',
            acompanamiento_incluido='Papas rústicas', precio=Decimal('8000.00'),
        )
        cls.sola = OpcionPlato.objects.create(
            plato=cls.hamburguesa, tipo=OpcionPlato.Tipo.VARIANTE,
            nombre='Sola', recargo=0, activa=True, habitual=True,
        )
        cls.con_queso = OpcionPlato.objects.create(
            plato=cls.hamburguesa, tipo=OpcionPlato.Tipo.VARIANTE,
            nombre='Con queso', recargo=Decimal('500.00'), activa=True,
        )

    def setUp(self):
        self.url = f"{reverse('pedidos:crear')}?mesa={self.mesa.pk}"

    def enviar(self, anterior, accion, **datos):
        return self.client.post(self.url, {
            'borrador': anterior.context['token'],
            'accion': accion,
            **datos,
        })

    def test_separa_dos_florencia_y_muestra_la_alerta_solo_en_la_segunda(self):
        ficha = self.client.get(reverse('mesas:detalle', args=[self.mesa.pk]))
        self.assertContains(ficha, f'href="{self.url}"')
        carta = self.client.get(self.url)
        habitual = self.enviar(carta, f'habitual:{self.florencia.pk}')
        personalizada = self.enviar(habitual, f'personalizar:{self.florencia.pk}')
        pedido = self.enviar(
            personalizada, f'agregar:{self.florencia.pk}',
            cantidad=1, ingrediente=[self.aceitunas.pk],
            alergia_informada='on', detalle_alergia='Alergia a las aceitunas negras',
        )
        resumen = self.enviar(pedido, 'revisar')
        self.assertContains(resumen, 'Pedido · Mesa 4')
        self.assertContains(resumen, 'Alergia informada', count=1)
        self.assertContains(resumen, 'Sin aceitunas negras')
        self.assertEqual([linea.datos['alergia'] for linea in resumen.context['resumen']], [
            '', 'Alergia a las aceitunas negras',
        ])
        self.assertEqual(Pedido.objects.count(), 0)
        self.assertRedirects(self.enviar(resumen, 'confirmar'), reverse('mesas:plano'))
        primera, segunda = Pedido.objects.order_by('pk')
        self.assertEqual(primera.alergia_informada, '')
        self.assertEqual(segunda.alergia_informada, 'Alergia a las aceitunas negras')
        self.assertIn('Sin aceitunas negras', segunda.indicaciones)

        cocina = self.client.get(reverse('pedidos:lista'))
        self.assertContains(cocina, 'Alergia informada', count=1)
        self.assertContains(cocina, 'alert-danger')
        self.assertContains(cocina, 'Sin aceitunas negras')
        self.client.post(reverse('pedidos:avanzar', args=[segunda.pk]), {'desde': 'pendiente'})
        cocina = self.client.get(reverse('pedidos:lista') + '?estado=en_preparacion')
        self.assertContains(cocina, 'Alergia a las aceitunas negras')
        self.assertContains(self.client.get(reverse('pedidos:detalle', args=[segunda.pk])), 'Alergia informada')

    def test_hamburguesa_con_queso_incluye_papas_y_calcula_el_recargo(self):
        carta = self.client.get(self.url)
        pedido = self.enviar(carta, f'agregar:{self.hamburguesa.pk}', cantidad=2, variante=self.con_queso.pk)
        resumen = self.enviar(pedido, 'revisar')
        self.assertContains(resumen, 'Con queso')
        self.assertContains(resumen, 'papas rústicas')
        self.assertEqual(resumen.context['resumen'][0].precio_unitario, Decimal('8500.00'))
        self.assertEqual(resumen.context['total'], Decimal('17000.00'))
        self.assertRedirects(self.enviar(resumen, 'confirmar'), reverse('mesas:plano'))
        guardado = Pedido.objects.get()
        self.assertIn('papas rústicas', guardado.indicaciones)
        self.assertIn('Con queso', guardado.indicaciones)
        self.assertEqual(guardado.precio_unitario, Decimal('8500.00'))

    def test_pide_vino_por_copa_y_por_botella_como_presentaciones_distintas(self):
        call_command('cargar_demo', stdout=StringIO())
        copa = Plato.objects.get(codigo_carta='santa-julia-malbec-150')
        botella = Plato.objects.get(codigo_carta='santa-julia-malbec-750')
        carta = self.client.get(self.url)
        self.assertContains(carta, '<h2 class="h5">Bebidas</h2>', html=True)
        self.assertContains(carta, copa.nombre)
        self.assertContains(carta, botella.nombre)

        pedido = self.enviar(carta, f'habitual:{copa.pk}')
        pedido = self.enviar(pedido, f'habitual:{botella.pk}')
        resumen = self.enviar(pedido, 'revisar')
        self.assertEqual(resumen.context['total'], Decimal('22000.00'))
        self.assertRedirects(self.enviar(resumen, 'confirmar'), reverse('mesas:plano'))

        cocina = self.client.get(reverse('pedidos:lista'))
        self.assertContains(cocina, copa.nombre)
        self.assertContains(cocina, botella.nombre)
        self.assertEqual(
            dict(Pedido.objects.values_list('plato_id', 'precio_unitario')),
            {copa.pk: Decimal('5500.00'), botella.pk: Decimal('16500.00')},
        )

    def test_quitar_un_ingrediente_sin_marcar_alergia_solo_cambia_la_preparacion(self):
        carta = self.client.get(self.url)
        pedido = self.enviar(
            carta, f'agregar:{self.florencia.pk}',
            cantidad=1, ingrediente=[self.aceitunas.pk], detalle_alergia='Aceitunas negras',
        )
        resumen = self.enviar(pedido, 'revisar')
        self.assertContains(resumen, 'Sin aceitunas negras')
        self.assertNotContains(resumen, 'Alergia informada')
        self.enviar(resumen, 'confirmar')
        self.assertEqual(Pedido.objects.get().alergia_informada, '')

    def test_marcar_alergia_requiere_escribir_lo_que_informo_el_cliente(self):
        carta = self.client.get(self.url)
        respuesta = self.enviar(carta, f'agregar:{self.florencia.pk}', cantidad=1, alergia_informada='on')
        self.assertContains(respuesta, 'Escribí qué alergia informó el cliente.')
        self.assertEqual(respuesta.context['resumen'], [])

    def test_opcion_de_otro_plato_se_rechaza(self):
        carta = self.client.get(self.url)
        respuesta = self.enviar(carta, f'agregar:{self.hamburguesa.pk}', cantidad=1, variante=self.aceitunas.pk)
        self.assertContains(respuesta, 'La opción seleccionada ya no está disponible para este plato.')
        self.assertEqual(respuesta.context['resumen'], [])

    def test_opcion_desactivada_preserva_el_borrador(self):
        carta = self.client.get(self.url)
        habitual = self.enviar(carta, f'habitual:{self.florencia.pk}')
        pedido = self.enviar(habitual, f'agregar:{self.hamburguesa.pk}', cantidad=1, variante=self.con_queso.pk)
        resumen = self.enviar(pedido, 'revisar')
        OpcionPlato.objects.filter(pk=self.con_queso.pk).update(activa=False)
        respuesta = self.enviar(resumen, 'confirmar')
        self.assertContains(respuesta, 'Ya no está disponible la opción Con queso para Hamburguesa.')
        self.assertEqual([linea.nombre for linea in respuesta.context['resumen']], ['Florencia', 'Hamburguesa'])
        self.assertEqual(Pedido.objects.count(), 0)
        respuesta = self.enviar(respuesta, 'quitar:1')
        respuesta = self.enviar(respuesta, 'revisar')
        self.assertRedirects(self.enviar(respuesta, 'confirmar'), reverse('mesas:plano'))
        self.assertEqual(Pedido.objects.get().plato, self.florencia)

    def test_borrador_anterior_se_rechaza_si_la_mesa_cambia_de_grupo(self):
        carta = self.client.get(self.url)
        pedido = self.enviar(carta, f'habitual:{self.florencia.pk}')
        resumen = self.enviar(pedido, 'revisar')
        liberar_mesa(self.mesa)
        ubicar_clientes(self.mesa, 2)
        respuesta = self.enviar(resumen, 'confirmar')
        self.assertContains(respuesta, 'Cambió el grupo de la Mesa 4.')
        self.assertEqual(Pedido.objects.count(), 0)

    def test_el_detalle_conserva_precio_y_extras_del_momento_del_pedido(self):
        extra = OpcionPlato.objects.create(
            plato=self.hamburguesa, tipo=OpcionPlato.Tipo.EXTRA, nombre='Huevo frito', recargo=250, activa=True,
        )
        carta = self.client.get(self.url)
        pedido = self.enviar(
            carta, f'agregar:{self.hamburguesa.pk}', cantidad=1, variante=self.con_queso.pk, extra=[extra.pk],
        )
        resumen = self.enviar(pedido, 'revisar')
        self.enviar(resumen, 'confirmar')
        Plato.objects.filter(pk=self.hamburguesa.pk).update(precio=9999)
        OpcionPlato.objects.filter(pk=extra.pk).update(nombre='Huevo revuelto', recargo=500)
        guardado = Pedido.objects.get()
        detalle = self.client.get(reverse('pedidos:detalle', args=[guardado.pk]))
        self.assertEqual(guardado.precio_unitario, Decimal('8750.00'))
        self.assertContains(detalle, 'Huevo frito')
        self.assertContains(detalle, '$ 8.750')
        self.assertNotContains(detalle, '$ 9.999')
        self.assertNotContains(detalle, 'Huevo revuelto')

    def test_precio_cambiado_antes_de_confirmar_requiere_otro_resumen(self):
        carta = self.client.get(self.url)
        pedido = self.enviar(carta, f'habitual:{self.florencia.pk}')
        resumen = self.enviar(pedido, 'revisar')
        Plato.objects.filter(pk=self.florencia.pk).update(precio=7500)
        respuesta = self.enviar(resumen, 'confirmar')
        self.assertContains(respuesta, 'Revisá los precios del resumen antes de enviar el pedido.')
        self.assertEqual(respuesta.context['total'], Decimal('7500.00'))
        self.assertFalse(Pedido.objects.exists())
        self.assertRedirects(self.enviar(respuesta, 'confirmar'), reverse('mesas:plano'))
        self.assertEqual(Pedido.objects.get().precio_unitario, Decimal('7500.00'))

    def test_doble_confirmacion_guarda_un_solo_envio(self):
        carta = self.client.get(self.url)
        pedido = self.enviar(carta, f'habitual:{self.florencia.pk}')
        pedido = self.enviar(pedido, f'habitual:{self.hamburguesa.pk}')
        resumen = self.enviar(pedido, 'revisar')
        self.enviar(resumen, 'confirmar')
        self.assertRedirects(self.enviar(resumen, 'confirmar'), reverse('mesas:plano'))
        self.assertEqual(Pedido.objects.count(), 2)


class CuentaDeLaMesaTest(DatosDePrueba):

    def test_suma_los_pedidos_del_grupo(self):
        crear_pedidos(self.mesa, {self.ravioles.pk: 2, self.flan.pk: 1})
        pedidos, total, sin_entregar = cuenta_de_la_mesa(self.mesa)
        self.assertEqual(len(pedidos), 2)
        self.assertEqual(total, Decimal('12500.00'))
        self.assertEqual(sin_entregar, 2)

    def test_no_mezcla_grupos_distintos(self):
        crear_pedidos(self.mesa, {self.ravioles.pk: 1})
        liberar_mesa(self.mesa)
        ubicar_clientes(self.mesa, 3)
        crear_pedidos(self.mesa, {self.flan.pk: 2})
        pedidos, total, _ = cuenta_de_la_mesa(self.mesa)
        self.assertEqual([pedido.plato for pedido in pedidos], [self.flan])
        self.assertEqual(total, Decimal('5000.00'))

    def test_mesa_libre_no_tiene_cuenta(self):
        with self.assertRaises(ValidationError):
            cuenta_de_la_mesa(self.mesa_sin_clientes)

    def test_entregados_no_cuentan_como_pendientes(self):
        pedido = crear_pedidos(self.mesa, {self.ravioles.pk: 1})[0]
        for _ in range(3):
            avanzar_estado(pedido)
        _, _, sin_entregar = cuenta_de_la_mesa(self.mesa)
        self.assertEqual(sin_entregar, 0)

    def test_pantalla_de_cuenta(self):
        crear_pedidos(self.mesa, {self.ravioles.pk: 2})
        respuesta = self.client.get(reverse('pedidos:cuenta') + f'?mesa={self.mesa.pk}')
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Cuenta · Mesa 1')
        self.assertContains(respuesta, 'Total $ 10.000')
        self.assertContains(respuesta, 'todavía no se entregó')

    def test_pantalla_de_cuenta_con_mesa_libre(self):
        respuesta = self.client.get(reverse('pedidos:cuenta') + f'?mesa={self.mesa_sin_clientes.pk}')
        self.assertContains(respuesta, 'Elegí una mesa ocupada')


class CuentaIncompletaTest(DatosDePrueba):

    def test_pedido_sin_precio_marca_la_cuenta_incompleta(self):
        pedido = crear_pedidos(self.mesa, {self.ravioles.pk: 1})[0]
        Pedido.objects.filter(pk=pedido.pk).update(precio_unitario=None)
        respuesta = self.client.get(reverse('pedidos:cuenta') + f'?mesa={self.mesa.pk}')
        self.assertContains(respuesta, 'Cuenta incompleta')
        self.assertContains(respuesta, 'Total parcial $ 0')
        self.assertNotContains(respuesta, '>Total $')

    def test_cuenta_completa_no_muestra_el_aviso(self):
        crear_pedidos(self.mesa, {self.ravioles.pk: 1})
        respuesta = self.client.get(reverse('pedidos:cuenta') + f'?mesa={self.mesa.pk}')
        self.assertNotContains(respuesta, 'Cuenta incompleta')
        self.assertContains(respuesta, 'Total $ 5.000')


class EnlaceCuentaDesdeCocinaTest(DatosDePrueba):

    def test_historial_de_un_grupo_anterior_no_enlaza_la_cuenta(self):
        anterior = crear_pedidos(self.mesa, {self.ravioles.pk: 1})[0]
        for _ in range(3):
            avanzar_estado(anterior)
        liberar_mesa(self.mesa)
        ubicar_clientes(self.mesa, 2)
        anterior.refresh_from_db()
        self.assertFalse(anterior.es_de_la_ocupacion_actual)
        respuesta = self.client.get(reverse('pedidos:lista') + '?estado=entregado')
        self.assertContains(respuesta, 'Ravioles')
        self.assertNotContains(respuesta, 'Ver cuenta actual')

    def test_pedido_del_grupo_actual_enlaza_la_cuenta(self):
        crear_pedidos(self.mesa, {self.ravioles.pk: 1})
        respuesta = self.client.get(reverse('pedidos:lista'))
        self.assertContains(respuesta, 'Ver cuenta actual')



@skipUnless(PLATOS_MUESTRA_PAUSADOS, 'Falta el cambio de Platos (menu_para_mozo).')
class CartaConPlatosPausadosTest(DatosDePrueba):
    """El mozo ve los platos pausados en gris, sin botón para agregarlos."""

    def setUp(self):
        super().setUp()
        Plato.objects.filter(pk=self.flan.pk).update(activo=False)
        self.url = reverse('pedidos:crear') + f'?mesa={self.mesa.pk}'

    def test_el_pausado_aparece_sin_botones_y_con_aviso(self):
        carta = self.client.get(self.url)
        self.assertContains(carta, 'No disponible')
        self.assertContains(carta, 'Hoy no hay:')
        self.assertContains(carta, self.flan.nombre)
        self.assertNotContains(carta, f'value="habitual:{self.flan.pk}"')
        self.assertNotContains(carta, f'value="personalizar:{self.flan.pk}"')
        self.assertContains(carta, f'value="personalizar:{self.ravioles.pk}"')

    def test_aunque_lo_fuercen_no_se_agrega(self):
        carta = self.client.get(self.url)
        token = carta.context['token']
        respuesta = self.client.post(self.url, {'borrador': token, 'accion': f'habitual:{self.flan.pk}'})
        self.assertContains(respuesta, 'El plato ya no está disponible.')
        self.assertEqual(respuesta.context['resumen'], [])


class CocinaPorMesaTest(DatosDePrueba):
    """La cocina muestra una tarjeta por visita, con los platos agrupados por estado."""

    def test_los_platos_de_una_mesa_van_en_una_tarjeta(self):
        crear_pedidos(self.mesa, {self.ravioles.pk: 1, self.flan.pk: 2})
        cocina = self.client.get(reverse('pedidos:lista'))
        self.assertEqual(len(cocina.context['tarjetas']), 1)
        tarjeta = cocina.context['tarjetas'][0]
        self.assertEqual(tarjeta['mesa'], self.mesa)
        self.assertEqual(len(tarjeta['grupos']), 1)
        self.assertContains(cocina, 'Pasar a preparación')

    def test_un_boton_avanza_todo_el_grupo(self):
        pedidos = crear_pedidos(self.mesa, {self.ravioles.pk: 1, self.flan.pk: 2})
        respuesta = self.client.post(reverse('pedidos:avanzar_grupo'), {
            'desde': 'pendiente', 'pedidos': [p.pk for p in pedidos],
        })
        self.assertRedirects(respuesta, reverse('pedidos:lista'))
        self.assertEqual(set(Pedido.objects.values_list('estado', flat=True)), {'en_preparacion'})

    def test_tres_visitas_de_la_misma_mesa_conservan_sus_comandas(self):
        primera = crear_pedidos(self.mesa, {self.ravioles.pk: 1, self.flan.pk: 1})
        liberar_mesa(self.mesa)
        ubicar_clientes(self.mesa, 2)
        segunda = crear_pedidos(self.mesa, {self.flan.pk: 1})
        liberar_mesa(self.mesa)
        ubicar_clientes(self.mesa, 2)
        tercera = crear_pedidos(self.mesa, {self.ravioles.pk: 2})

        cocina = self.client.get(reverse('pedidos:lista'))
        tarjetas = cocina.context['tarjetas']
        self.assertContains(cocina, '<article class="card cocina-tarjeta', count=3)
        self.assertEqual(cocina.context['en_curso'], 3)
        self.assertIn(('pendiente', 'Pendiente', 3), cocina.context['estados'])
        self.assertEqual([tarjeta['actual'] for tarjeta in tarjetas], [False, False, True])
        self.assertEqual([tarjeta['grupos'][0]['pedidos'] for tarjeta in tarjetas], [primera, segunda, tercera])

        self.client.post(reverse('pedidos:avanzar_grupo'), {
            'desde': 'pendiente', 'pedidos': [pedido.pk for pedido in tarjetas[0]['grupos'][0]['pedidos']],
        })
        self.assertEqual(
            list(Pedido.objects.order_by('pk').values_list('estado', flat=True)),
            ['en_preparacion', 'en_preparacion', 'pendiente', 'pendiente'],
        )

    def test_rechaza_una_seleccion_que_mezcla_visitas(self):
        anterior = crear_pedidos(self.mesa, {self.ravioles.pk: 1})[0]
        liberar_mesa(self.mesa)
        ubicar_clientes(self.mesa, 2)
        actual = crear_pedidos(self.mesa, {self.flan.pk: 1})[0]
        respuesta = self.client.post(reverse('pedidos:avanzar_grupo'), {
            'desde': 'pendiente', 'pedidos': [anterior.pk, actual.pk],
        }, follow=True)
        self.assertContains(respuesta, 'Elegí platos de una misma visita.')
        self.assertEqual(set(Pedido.objects.values_list('estado', flat=True)), {'pendiente'})

    def test_doble_toque_no_saltea_estados(self):
        pedidos = crear_pedidos(self.mesa, {self.ravioles.pk: 1})
        datos = {'desde': 'pendiente', 'pedidos': [pedidos[0].pk]}
        self.client.post(reverse('pedidos:avanzar_grupo'), datos)
        self.client.post(reverse('pedidos:avanzar_grupo'), datos)
        pedidos[0].refresh_from_db()
        self.assertEqual(pedidos[0].estado, 'en_preparacion')

    def test_estados_distintos_se_separan_con_lo_listo_primero(self):
        primero, segundo = crear_pedidos(self.mesa, {self.ravioles.pk: 1, self.flan.pk: 1})
        avanzar_estado(primero)
        avanzar_estado(primero)
        cocina = self.client.get(reverse('pedidos:lista'))
        grupos = cocina.context['tarjetas'][0]['grupos']
        self.assertEqual([g['estado'] for g in grupos], ['listo', 'pendiente'])
        self.assertContains(cocina, 'Entregar')

    def test_las_pestanas_cuentan_mesas(self):
        crear_pedidos(self.mesa, {self.ravioles.pk: 1, self.flan.pk: 1})
        cocina = self.client.get(reverse('pedidos:lista'))
        self.assertEqual(cocina.context['en_curso'], 1)
        self.assertIn(('pendiente', 'Pendiente', 1), cocina.context['estados'])

    def test_solo_post(self):
        self.assertEqual(self.client.get(reverse('pedidos:avanzar_grupo')).status_code, 405)

    def test_el_mensaje_dice_a_que_estado_pasaron(self):
        uno = crear_pedidos(self.mesa, {self.ravioles.pk: 1})
        respuesta = self.client.post(reverse('pedidos:avanzar_grupo'), {
            'desde': 'pendiente', 'pedidos': [uno[0].pk],
        }, follow=True)
        self.assertContains(respuesta, '1 plato pasó a &quot;En preparación&quot;')
        dos = crear_pedidos(self.mesa, {self.ravioles.pk: 1, self.flan.pk: 1})
        respuesta = self.client.post(reverse('pedidos:avanzar_grupo'), {
            'desde': 'pendiente', 'pedidos': [p.pk for p in dos],
        }, follow=True)
        self.assertContains(respuesta, '2 platos pasaron a &quot;En preparación&quot;')


class PedidoAdminTest(DatosDePrueba):
    def setUp(self):
        super().setUp()
        usuario = get_user_model().objects.create_superuser(username='staff')
        self.client.force_login(usuario)
        self.alta = reverse('admin:pedidos_pedido_add')
        self.datos = {
            'mesa': self.mesa.pk,
            'plato': self.ravioles.pk,
            'cantidad': 2,
            'estado': Pedido.Estado.PENDIENTE,
        }

    def test_alta_rechaza_mesas_no_ocupadas_y_platos_pausados(self):
        for mesa in (self.mesa_cerrada, self.mesa_sin_clientes):
            with self.subTest(mesa=mesa):
                respuesta = self.client.post(self.alta, {**self.datos, 'mesa': mesa.pk})
                self.assertIn('mesa', respuesta.context['adminform'].form.errors)
        respuesta = self.client.post(self.alta, {**self.datos, 'plato': self.no_disponible.pk})
        self.assertIn('plato', respuesta.context['adminform'].form.errors)
        self.assertFalse(Pedido.objects.exists())

    def test_alta_empieza_en_pendiente_y_guarda_el_precio_y_la_visita(self):
        respuesta = self.client.post(self.alta, {**self.datos, 'estado': Pedido.Estado.ENTREGADO})
        self.assertContains(respuesta, 'Un pedido nuevo debe empezar en Pendiente.')
        self.assertFalse(Pedido.objects.exists())

        respuesta = self.client.post(self.alta, self.datos)
        self.assertRedirects(respuesta, reverse('admin:pedidos_pedido_changelist'))
        pedido = Pedido.objects.get()
        self.assertEqual(pedido.estado, Pedido.Estado.PENDIENTE)
        self.assertEqual(pedido.ocupada_desde, self.mesa.ocupada_desde)
        self.assertEqual(pedido.precio_unitario, self.ravioles.precio)

    def test_edicion_solo_avanza_un_estado_y_conserva_mesa_y_plato(self):
        pedido = crear_pedidos(self.mesa, {self.ravioles.pk: 1})[0]
        cambio = reverse('admin:pedidos_pedido_change', args=[pedido.pk])
        respuesta = self.client.post(cambio, {**self.datos, 'estado': Pedido.Estado.ENTREGADO})
        self.assertContains(respuesta, 'El pedido solo puede pasar al siguiente estado.')
        pedido.refresh_from_db()
        self.assertEqual(pedido.estado, Pedido.Estado.PENDIENTE)

        respuesta = self.client.post(cambio, {
            **self.datos, 'estado': Pedido.Estado.EN_PREPARACION,
            'mesa': self.mesa_cerrada.pk, 'plato': self.flan.pk,
        })
        self.assertRedirects(respuesta, reverse('admin:pedidos_pedido_changelist'))
        pedido.refresh_from_db()
        self.assertEqual(pedido.estado, Pedido.Estado.EN_PREPARACION)
        self.assertEqual((pedido.mesa, pedido.plato), (self.mesa, self.ravioles))

        respuesta = self.client.post(cambio, self.datos)
        self.assertContains(respuesta, 'El pedido solo puede pasar al siguiente estado.')
