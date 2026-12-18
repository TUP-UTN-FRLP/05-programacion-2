from itertools import combinations

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.http import HttpResponse
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import include, path, reverse
from django.utils import timezone

from mesas.models import PLANO_ALTO, PLANO_ANCHO, ElementoPlano, Mesa
from mesas.plano import se_tapan
from mesas.servicios import (
    agregar_elemento,
    buscar_lugar_para,
    cambiar_forma,
    eliminar_mesa,
    girar_elemento,
    liberar_mesa,
    mover,
    redimensionar_elemento,
    ubicar_clientes,
)


class MesaModeloTest(TestCase):

    def test_mesa_valida_se_guarda(self):
        mesa = Mesa(numero=4, capacidad=4)
        mesa.full_clean()
        mesa.save()
        self.assertEqual(Mesa.objects.count(), 1)

    def test_texto_de_la_mesa(self):
        mesa = Mesa.objects.create(numero=4, capacidad=4)
        self.assertEqual(str(mesa), 'Mesa 4')

    def test_mesa_nueva_esta_abierta(self):
        mesa = Mesa.objects.create(numero=4, capacidad=4)
        self.assertTrue(mesa.abierta)

    def test_numero_cero_es_invalido(self):
        mesa = Mesa(numero=0, capacidad=4)
        with self.assertRaises(ValidationError):
            mesa.full_clean()

    def test_capacidad_cero_es_invalida(self):
        mesa = Mesa(numero=5, capacidad=0)
        with self.assertRaises(ValidationError):
            mesa.full_clean()

    def test_capacidad_mayor_a_20_es_invalida(self):
        mesa = Mesa(numero=5, capacidad=21)
        with self.assertRaises(ValidationError):
            mesa.full_clean()

    def test_numero_repetido_es_invalido(self):
        Mesa.objects.create(numero=4, capacidad=4)
        mesa = Mesa(numero=4, capacidad=2)
        with self.assertRaises(ValidationError):
            mesa.full_clean()

    def test_numero_con_texto_es_invalido(self):
        mesa = Mesa(numero='abc', capacidad=4)
        with self.assertRaises(ValidationError) as contexto:
            mesa.full_clean()
        self.assertIn('numero', contexto.exception.message_dict)

    def test_capacidad_con_texto_es_invalida(self):
        mesa = Mesa(numero=4, capacidad='abc')
        with self.assertRaises(ValidationError) as contexto:
            mesa.full_clean()
        self.assertIn('capacidad', contexto.exception.message_dict)


class MesaServiciosTest(TestCase):

    def test_eliminar_mesa_sin_pedidos(self):
        mesa = Mesa.objects.create(numero=4, capacidad=4)
        eliminar_mesa(mesa)
        self.assertEqual(Mesa.objects.count(), 0)


class MesaVistasTest(TestCase):

    def test_mesas_abre_directo_el_salon(self):
        Mesa.objects.create(numero=4, capacidad=4)
        respuesta = self.client.get(reverse('mesas:lista'))
        self.assertRedirects(respuesta, reverse('mesas:plano'))
        self.assertContains(self.client.get(reverse('mesas:plano')), 'Mesa 4')

    def test_alta_valida_crea_la_mesa(self):
        respuesta = self.client.post(reverse('mesas:crear'), {
            'numero': 8,
            'capacidad': 6,
            'forma': 'cuadrada',
            'abierta': 'on',
        })
        mesa = Mesa.objects.get(numero=8)
        self.assertRedirects(respuesta, reverse('mesas:detalle', args=[mesa.pk]))

    def test_alta_invalida_no_crea_la_mesa(self):
        respuesta = self.client.post(reverse('mesas:crear'), {
            'numero': 9,
            'capacidad': 0,
            'forma': 'cuadrada',
        })
        self.assertEqual(Mesa.objects.count(), 0)
        self.assertContains(respuesta, 'La capacidad debe estar entre 1 y 20 personas.')

    def test_editar_permite_cerrar_la_mesa(self):
        mesa = Mesa.objects.create(numero=4, capacidad=4)
        self.client.post(reverse('mesas:editar', args=[mesa.pk]), {
            'numero': 4,
            'capacidad': 4,
            'forma': 'cuadrada',
        })
        mesa.refresh_from_db()
        self.assertFalse(mesa.abierta)

    def test_baja_elimina_la_mesa(self):
        mesa = Mesa.objects.create(numero=4, capacidad=4)
        respuesta = self.client.post(reverse('mesas:eliminar', args=[mesa.pk]))
        self.assertRedirects(respuesta, reverse('mesas:plano'))
        self.assertFalse(Mesa.objects.filter(pk=mesa.pk).exists())

    def test_detalle_muestra_los_datos_de_la_mesa(self):
        mesa = Mesa.objects.create(numero=4, capacidad=6)
        respuesta = self.client.get(reverse('mesas:detalle', args=[mesa.pk]))
        self.assertContains(respuesta, 'Mesa 4')
        self.assertContains(respuesta, '6 personas')

    def test_detalle_de_mesa_inexistente_da_404(self):
        respuesta = self.client.get(reverse('mesas:detalle', args=[999]))
        self.assertEqual(respuesta.status_code, 404)


class MesaPlanoModeloTest(TestCase):

    def test_mesa_nueva_esta_libre(self):
        mesa = Mesa.objects.create(numero=1, capacidad=4)
        self.assertFalse(mesa.ocupada)

    def test_mesa_que_se_sale_del_plano_es_invalida(self):
        mesa = Mesa(numero=1, capacidad=4, forma='larga', pos_x=PLANO_ANCHO - 10, pos_y=0)
        with self.assertRaises(ValidationError) as contexto:
            mesa.full_clean()
        self.assertIn('pos_x', contexto.exception.message_dict)

    def test_no_se_cierra_una_mesa_con_clientes(self):
        mesa = Mesa(numero=1, capacidad=4, personas=2, abierta=False)
        with self.assertRaises(ValidationError) as contexto:
            mesa.full_clean()
        self.assertIn('abierta', contexto.exception.message_dict)

    def test_mas_de_dos_sillas_extra_es_invalido(self):
        mesa = Mesa(numero=1, capacidad=4, sillas_extra=3)
        with self.assertRaises(ValidationError) as contexto:
            mesa.full_clean()
        self.assertIn('sillas_extra', contexto.exception.message_dict)

    def test_elemento_que_se_sale_del_plano_es_invalido(self):
        elemento = ElementoPlano(tipo='barra', pos_x=0, pos_y=500, ancho=96, alto=260)
        with self.assertRaises(ValidationError) as contexto:
            elemento.full_clean()
        self.assertIn('pos_y', contexto.exception.message_dict)


class UbicarClientesTest(TestCase):

    def setUp(self):
        self.mesa = Mesa.objects.create(numero=4, capacidad=4)

    def test_ubicar_en_mesa_libre(self):
        ubicar_clientes(self.mesa, 3)
        self.mesa.refresh_from_db()
        self.assertEqual(self.mesa.personas, 3)
        self.assertTrue(self.mesa.ocupada)

    def test_ubicar_con_sillas_extra(self):
        ubicar_clientes(self.mesa, 6, sillas_extra=2)
        self.mesa.refresh_from_db()
        self.assertEqual(self.mesa.sillas_extra, 2)

    def test_no_entran_mas_personas_que_sillas(self):
        with self.assertRaises(ValidationError):
            ubicar_clientes(self.mesa, 7, sillas_extra=2)
        self.mesa.refresh_from_db()
        self.assertFalse(self.mesa.ocupada)

    def test_no_se_ubica_en_mesa_cerrada(self):
        self.mesa.abierta = False
        self.mesa.save()
        with self.assertRaises(ValidationError):
            ubicar_clientes(self.mesa, 2)

    def test_no_se_ubica_en_mesa_ocupada(self):
        ubicar_clientes(self.mesa, 2)
        with self.assertRaises(ValidationError):
            ubicar_clientes(self.mesa, 2)

    def test_no_se_agregan_mas_de_dos_sillas(self):
        with self.assertRaises(ValidationError):
            ubicar_clientes(self.mesa, 2, sillas_extra=3)

    def test_liberar_mesa(self):
        ubicar_clientes(self.mesa, 5, sillas_extra=1)
        liberar_mesa(self.mesa)
        self.mesa.refresh_from_db()
        self.assertEqual(self.mesa.personas, 0)
        self.assertEqual(self.mesa.sillas_extra, 0)

    def test_no_se_da_de_baja_una_mesa_con_clientes(self):
        ubicar_clientes(self.mesa, 2)
        with self.assertRaises(ValidationError):
            eliminar_mesa(self.mesa)
        self.assertTrue(Mesa.objects.filter(pk=self.mesa.pk).exists())


class ArmarPlanoTest(TestCase):

    def test_mover_mesa(self):
        mesa = Mesa.objects.create(numero=1, capacidad=4, pos_x=100, pos_y=100)
        mover(mesa, 'derecha')
        mesa.refresh_from_db()
        self.assertEqual(mesa.pos_x, 120)

    def test_mover_no_saca_la_mesa_del_plano(self):
        mesa = Mesa.objects.create(numero=1, capacidad=4, pos_x=0, pos_y=0)
        mover(mesa, 'izquierda')
        mesa.refresh_from_db()
        self.assertEqual(mesa.pos_x, 0)

    def test_cambiar_forma_acomoda_la_mesa_dentro_del_plano(self):
        mesa = Mesa.objects.create(numero=1, capacidad=4, pos_x=PLANO_ANCHO - 84, pos_y=0)
        cambiar_forma(mesa, 'larga')
        mesa.refresh_from_db()
        self.assertEqual(mesa.forma, 'larga')
        self.assertLessEqual(mesa.pos_x + mesa.ancho, PLANO_ANCHO)

    def test_agregar_elemento(self):
        elemento = agregar_elemento('barra')
        self.assertEqual(elemento.ancho, 96)
        self.assertEqual(ElementoPlano.objects.count(), 1)

    def test_girar_elemento(self):
        elemento = agregar_elemento('entrada')
        girar_elemento(elemento)
        elemento.refresh_from_db()
        self.assertEqual((elemento.ancho, elemento.alto), (24, 120))

    def test_agrandar_elemento(self):
        elemento = agregar_elemento('cocina')
        redimensionar_elemento(elemento, 40)
        elemento.refresh_from_db()
        self.assertEqual(elemento.ancho, 200)


class PlanoVistasTest(TestCase):

    def setUp(self):
        self.mesa = Mesa.objects.create(numero=4, capacidad=4, pos_x=100, pos_y=260)

    def test_plano_muestra_las_mesas(self):
        respuesta = self.client.get(reverse('mesas:plano'))
        self.assertContains(respuesta, 'Mesa 4')

    def test_ubicar_desde_el_plano(self):
        respuesta = self.client.post(reverse('mesas:ubicar', args=[self.mesa.pk]), {
            'personas': 3,
            'sillas_extra': 0,
        })
        self.assertEqual(respuesta.status_code, 302)
        self.mesa.refresh_from_db()
        self.assertEqual(self.mesa.personas, 3)

    def test_ubicar_de_mas_muestra_error_y_no_ocupa(self):
        respuesta = self.client.post(reverse('mesas:ubicar', args=[self.mesa.pk]), {
            'personas': 9,
            'sillas_extra': 0,
        }, follow=True)
        self.assertContains(respuesta, 'Faltan 5 sillas')
        self.mesa.refresh_from_db()
        self.assertFalse(self.mesa.ocupada)

    def test_armar_mueve_la_mesa(self):
        x_antes = self.mesa.pos_x
        self.client.post(reverse('mesas:armar_mesa', args=[self.mesa.pk]), {'accion': 'abajo'})
        self.mesa.refresh_from_db()
        self.assertEqual(self.mesa.pos_x, x_antes)
        self.assertEqual(self.mesa.pos_y, 280)

    def test_armar_agrega_un_elemento(self):
        self.client.post(reverse('mesas:nuevo_elemento'), {'tipo': 'entrada'})
        self.assertTrue(ElementoPlano.objects.filter(tipo='entrada').exists())

    def test_pantalla_de_armado(self):
        respuesta = self.client.get(reverse('mesas:armar'))
        self.assertContains(respuesta, 'Armá tu plano')


def _rectangulo(mesa):
    return (mesa.pos_x, mesa.pos_y, mesa.ancho, mesa.alto)


def _ninguna_se_tapa(test, mesas):
    # separacion=2 * (SEPARACION_SILLA + TAMANO_SILLA / 2): ni las mesas ni sus sillas se tocan.
    for a, b in combinations(mesas, 2):
        test.assertFalse(se_tapan(_rectangulo(a), _rectangulo(b), separacion=0), f'{a} tapa a {b}')
        test.assertFalse(se_tapan(_rectangulo(a), _rectangulo(b), separacion=33), f'las sillas de {a} y {b} se tocan')


def _todas_dentro_del_plano(test, mesas):
    for mesa in mesas:
        test.assertLessEqual(mesa.pos_x + mesa.ancho, PLANO_ANCHO)
        test.assertLessEqual(mesa.pos_y + mesa.alto, PLANO_ALTO)


class UbicacionDeMesasNuevasTest(TestCase):

    def test_dos_mesas_nuevas_desde_el_formulario_no_se_tapan(self):
        for numero in (1, 2):
            self.client.post(reverse('mesas:crear'), {
                'numero': numero, 'capacidad': 4, 'forma': 'cuadrada', 'abierta': 'on',
            })
        mesas = list(Mesa.objects.all())
        self.assertEqual(len(mesas), 2)
        self.assertNotEqual((mesas[0].pos_x, mesas[0].pos_y), (mesas[1].pos_x, mesas[1].pos_y))
        _ninguna_se_tapa(self, mesas)

    def test_mesa_nueva_esquiva_formas_distintas_y_elementos(self):
        agregar_elemento('barra')
        Mesa.objects.create(numero=1, capacidad=6, forma='larga')
        Mesa.objects.create(numero=2, capacidad=2, forma='redonda')
        Mesa.objects.create(numero=3, capacidad=4, forma='cuadrada')
        mesas = list(Mesa.objects.all())
        _ninguna_se_tapa(self, mesas)
        _todas_dentro_del_plano(self, mesas)
        barra = ElementoPlano.objects.get()
        for mesa in mesas:
            self.assertFalse(se_tapan(_rectangulo(mesa), (barra.pos_x, barra.pos_y, barra.ancho, barra.alto), 0))

    def test_plano_lleno_conserva_las_mesas_sin_lugar(self):
        for numero in range(1, 41):
            Mesa.objects.create(numero=numero, capacidad=4)
        self.assertEqual(Mesa.objects.count(), 40)
        ubicadas = [m for m in Mesa.objects.all() if m.en_plano]
        sin_lugar = [m for m in Mesa.objects.all() if not m.en_plano]
        self.assertEqual(len(ubicadas), 25)
        self.assertEqual(len(sin_lugar), 15)
        _ninguna_se_tapa(self, ubicadas)
        _todas_dentro_del_plano(self, ubicadas)

    def test_alta_con_plano_lleno_avisa_y_muestra_la_mesa_sin_lugar(self):
        for numero in range(1, 26):
            Mesa.objects.create(numero=numero, capacidad=4)
        respuesta = self.client.post(reverse('mesas:crear'), {
            'numero': 31, 'capacidad': 4, 'forma': 'cuadrada', 'abierta': 'on',
        }, follow=True)
        self.assertContains(respuesta, 'quedó sin lugar')
        self.assertFalse(Mesa.objects.get(numero=31).en_plano)
        plano = self.client.get(reverse('mesas:plano'))
        self.assertContains(plano, 'Sin lugar en el plano')

    def test_buscar_lugar_cuando_se_libera_espacio(self):
        for numero in range(1, 27):
            Mesa.objects.create(numero=numero, capacidad=4)
        sin_lugar = Mesa.objects.get(numero=26)
        with self.assertRaises(ValidationError):
            buscar_lugar_para(sin_lugar)
        Mesa.objects.get(numero=1).delete()
        buscar_lugar_para(sin_lugar)
        sin_lugar.refresh_from_db()
        self.assertTrue(sin_lugar.en_plano)
        _ninguna_se_tapa(self, [m for m in Mesa.objects.all() if m.en_plano])

    def test_no_se_mueve_una_mesa_sin_lugar(self):
        mesa = Mesa(numero=1, capacidad=4)
        mesa.pos_x = None
        mesa.pos_y = None
        Mesa.objects.bulk_create([mesa])
        with self.assertRaises(ValidationError):
            mover(Mesa.objects.get(numero=1), 'derecha')

    def test_cambiar_a_forma_larga_contra_el_borde_no_rompe_el_formulario(self):
        mesa = Mesa.objects.create(numero=1, capacidad=4, pos_x=PLANO_ANCHO - 84, pos_y=300)
        respuesta = self.client.post(reverse('mesas:editar', args=[mesa.pk]), {
            'numero': 1, 'capacidad': 4, 'forma': 'larga', 'abierta': 'on',
        })
        self.assertEqual(respuesta.status_code, 302)
        mesa.refresh_from_db()
        self.assertEqual(mesa.forma, 'larga')
        _todas_dentro_del_plano(self, [mesa])


class CapacidadConPersonasSentadasTest(TestCase):

    def setUp(self):
        self.mesa = Mesa.objects.create(numero=1, capacidad=4)
        ubicar_clientes(self.mesa, 4)

    def test_editar_capacidad_por_debajo_de_las_personas_muestra_error(self):
        respuesta = self.client.post(reverse('mesas:editar', args=[self.mesa.pk]), {
            'numero': 1, 'capacidad': 2, 'forma': 'cuadrada', 'abierta': 'on',
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('capacidad', respuesta.context['form'].errors)
        self.assertContains(respuesta, 'la capacidad no puede ser menor que 4')
        self.mesa.refresh_from_db()
        self.assertEqual(self.mesa.capacidad, 4)

    def test_editar_capacidad_cuando_los_lugares_alcanzan(self):
        respuesta = self.client.post(reverse('mesas:editar', args=[self.mesa.pk]), {
            'numero': 1, 'capacidad': 5, 'forma': 'cuadrada', 'abierta': 'on',
        })
        self.assertEqual(respuesta.status_code, 302)
        self.mesa.refresh_from_db()
        self.assertEqual(self.mesa.capacidad, 5)

    def test_achicar_capacidad_con_sillas_extra_que_alcanzan(self):
        liberar_mesa(self.mesa)
        ubicar_clientes(self.mesa, 6, sillas_extra=2)
        respuesta = self.client.post(reverse('mesas:editar', args=[self.mesa.pk]), {
            'numero': 1, 'capacidad': 4, 'forma': 'cuadrada', 'abierta': 'on',
        })
        self.assertEqual(respuesta.status_code, 302)
        self.mesa.refresh_from_db()
        self.assertEqual(self.mesa.lugares, 6)

    def test_modelo_rechaza_menos_lugares_que_personas(self):
        self.mesa.capacidad = 2
        with self.assertRaises(ValidationError) as contexto:
            self.mesa.full_clean()
        self.assertIn('capacidad', contexto.exception.message_dict)

    def test_capacidad_con_texto_no_rompe_clean(self):
        self.mesa.capacidad = 'abc'
        with self.assertRaises(ValidationError) as contexto:
            self.mesa.full_clean()
        self.assertIn('capacidad', contexto.exception.message_dict)

    def test_se_conserva_la_regla_de_cerrar_mesa_ocupada(self):
        self.mesa.abierta = False
        with self.assertRaises(ValidationError) as contexto:
            self.mesa.full_clean()
        self.assertIn('abierta', contexto.exception.message_dict)


class MigracionPlanoTest(TransactionTestCase):
    """Base con mesas creadas en 0002: al migrar, ninguna se pierde ni queda encimada."""

    desde = [('mesas', '0002_alter_mesa_capacidad_alter_mesa_numero')]
    hasta = [('mesas', '0004_ubicar_mesas_sin_superponer')]

    def _migrar(self, destino):
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(destino)
        return executor.loader.project_state(destino).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_26_mesas_existentes_se_conservan_sin_taparse(self):
        apps_viejas = self._migrar(self.desde)
        MesaVieja = apps_viejas.get_model('mesas', 'Mesa')
        for numero in range(1, 27):
            MesaVieja.objects.create(numero=numero, capacidad=4)

        apps_nuevas = self._migrar(self.hasta)
        MesaNueva = apps_nuevas.get_model('mesas', 'Mesa')
        mesas = list(MesaNueva.objects.order_by('numero'))
        # Se conservan las 26. En el plano entran 25 cuadradas sin que se pisen
        # las sillas: la que sobra queda sin lugar (visible en "Sin lugar en el plano").
        self.assertEqual([m.numero for m in mesas], list(range(1, 27)))
        ubicadas = [m for m in mesas if m.pos_x is not None]
        self.assertEqual(len(ubicadas), 25)
        self.assertEqual([m.numero for m in mesas if m.pos_x is None], [26])
        rectangulos = [(m.pos_x, m.pos_y, 84, 84) for m in ubicadas]
        for a, b in combinations(rectangulos, 2):
            self.assertFalse(se_tapan(a, b, separacion=0))
        for x, y, ancho, alto in rectangulos:
            self.assertLessEqual(x + ancho, PLANO_ANCHO)
            self.assertLessEqual(y + alto, PLANO_ALTO)

    def test_base_que_ya_tenia_la_0003_conserva_las_mesas_bien_ubicadas(self):
        apps_0003 = self._migrar([('mesas', '0003_plano_del_salon')])
        Mesa0003 = apps_0003.get_model('mesas', 'Mesa')
        Mesa0003.objects.create(numero=1, capacidad=4, pos_x=50, pos_y=60)
        Mesa0003.objects.create(numero=2, capacidad=4, pos_x=300, pos_y=300)
        Mesa0003.objects.create(numero=3, capacidad=4, pos_x=290, pos_y=260)
        Mesa0003.objects.create(numero=4, capacidad=4, pos_x=290, pos_y=260)

        apps_nuevas = self._migrar(self.hasta)
        MesaNueva = apps_nuevas.get_model('mesas', 'Mesa')
        mesas = {m.numero: m for m in MesaNueva.objects.all()}
        self.assertEqual(len(mesas), 4)
        self.assertEqual((mesas[1].pos_x, mesas[1].pos_y), (50, 60))
        self.assertEqual((mesas[2].pos_x, mesas[2].pos_y), (300, 300))
        rectangulos = [(m.pos_x, m.pos_y, 84, 84) for m in mesas.values()]
        for a, b in combinations(rectangulos, 2):
            self.assertFalse(se_tapan(a, b, separacion=0))


class MoverSinTaparTest(TestCase):

    def setUp(self):
        # Dos mesas contiguas, ubicadas solas en el plano: (14, 14) y (132, 14).
        self.primera = Mesa.objects.create(numero=1, capacidad=4)
        self.segunda = Mesa.objects.create(numero=2, capacidad=4)

    def test_mover_encima_de_otra_mesa_se_rechaza_y_no_cambia_la_posicion(self):
        antes = (self.primera.pos_x, self.primera.pos_y)
        with self.assertRaises(ValidationError):
            mover(self.primera, 'derecha')
        self.assertEqual((self.primera.pos_x, self.primera.pos_y), antes)
        self.primera.refresh_from_db()
        self.assertEqual((self.primera.pos_x, self.primera.pos_y), antes)

    def test_desde_armar_salon_muestra_aviso_y_conserva_la_posicion(self):
        antes = (self.primera.pos_x, self.primera.pos_y)
        respuesta = self.client.post(
            reverse('mesas:armar_mesa', args=[self.primera.pk]), {'accion': 'derecha'}, follow=True,
        )
        self.assertContains(respuesta, 'no puede ir ahí')
        self.primera.refresh_from_db()
        self.assertEqual((self.primera.pos_x, self.primera.pos_y), antes)

    def test_se_puede_mover_hacia_un_lugar_libre(self):
        mover(self.primera, 'abajo')
        self.primera.refresh_from_db()
        self.assertEqual((self.primera.pos_x, self.primera.pos_y), (14, 34))

    def test_la_otra_mesa_tampoco_puede_pisar_a_la_primera(self):
        antes = (self.segunda.pos_x, self.segunda.pos_y)
        with self.assertRaises(ValidationError):
            mover(self.segunda, 'izquierda')
        self.segunda.refresh_from_db()
        self.assertEqual((self.segunda.pos_x, self.segunda.pos_y), antes)


class OcupadaDesdeTest(TestCase):
    """ocupada_desde marca desde cuándo está sentado el grupo actual (lo usa Pedidos)."""

    def setUp(self):
        self.mesa = Mesa.objects.create(numero=1, capacidad=4)

    def test_mesa_libre_no_tiene_fecha(self):
        self.assertIsNone(self.mesa.ocupada_desde)

    def test_ubicar_clientes_guarda_la_hora(self):
        antes = timezone.now()
        ubicar_clientes(self.mesa, 3)
        despues = timezone.now()
        self.mesa.refresh_from_db()
        self.assertIsNotNone(self.mesa.ocupada_desde)
        self.assertTrue(antes <= self.mesa.ocupada_desde <= despues)

    def test_liberar_mesa_borra_la_hora(self):
        ubicar_clientes(self.mesa, 3)
        liberar_mesa(self.mesa)
        self.mesa.refresh_from_db()
        self.assertIsNone(self.mesa.ocupada_desde)

    def test_cada_grupo_tiene_su_propia_hora(self):
        ubicar_clientes(self.mesa, 2)
        self.mesa.refresh_from_db()
        primer_grupo = self.mesa.ocupada_desde
        liberar_mesa(self.mesa)
        ubicar_clientes(self.mesa, 4)
        self.mesa.refresh_from_db()
        self.assertGreater(self.mesa.ocupada_desde, primer_grupo)

    def test_ubicar_rechazado_no_guarda_hora(self):
        with self.assertRaises(ValidationError):
            ubicar_clientes(self.mesa, 9)
        self.mesa.refresh_from_db()
        self.assertIsNone(self.mesa.ocupada_desde)

    def test_el_salon_muestra_desde_cuando(self):
        ubicar_clientes(self.mesa, 3)
        respuesta = self.client.get(reverse('mesas:plano') + f'?mesa={self.mesa.pk}')
        self.assertContains(respuesta, '3 personas')
        self.assertContains(respuesta, 'Apertura: ')


class MigracionOcupadaDesdeTest(TransactionTestCase):
    """Al migrar, las mesas que ya tenían clientes reciben una fecha; las libres no."""

    def _migrar(self, destino):
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(destino)
        return executor.loader.project_state(destino).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_mesas_ocupadas_reciben_fecha_al_migrar(self):
        apps_0004 = self._migrar([('mesas', '0004_ubicar_mesas_sin_superponer')])
        Mesa0004 = apps_0004.get_model('mesas', 'Mesa')
        Mesa0004.objects.create(numero=1, capacidad=4, pos_x=14, pos_y=14, personas=3)
        Mesa0004.objects.create(numero=2, capacidad=4, pos_x=132, pos_y=14)

        apps_0005 = self._migrar([('mesas', '0005_mesa_ocupada_desde')])
        Mesa0005 = apps_0005.get_model('mesas', 'Mesa')
        self.assertIsNotNone(Mesa0005.objects.get(numero=1).ocupada_desde)
        self.assertIsNone(Mesa0005.objects.get(numero=2).ocupada_desde)


class AdminOcupacionSoloLecturaTest(TestCase):
    """Desde el admin no se puede cambiar la ocupación: se hace desde el Salón."""

    def setUp(self):
        User.objects.create_superuser('admin', 'admin@ejemplo.com', 'clave-de-prueba')
        self.client.login(username='admin', password='clave-de-prueba')

    def _guardar_en_admin(self, mesa, personas, sillas_extra=0):
        return self.client.post(reverse('admin:mesas_mesa_change', args=[mesa.pk]), {
            'numero': mesa.numero,
            'capacidad': mesa.capacidad,
            'abierta': 'on',
            'forma': mesa.forma,
            'pos_x': mesa.pos_x,
            'pos_y': mesa.pos_y,
            'personas': personas,
            'sillas_extra': sillas_extra,
            'ocupada_desde_0': '',
            'ocupada_desde_1': '',
        })

    def test_los_campos_de_ocupacion_son_solo_lectura(self):
        mesa = Mesa.objects.create(numero=1, capacidad=4)
        respuesta = self.client.get(reverse('admin:mesas_mesa_change', args=[mesa.pk]))
        formulario = respuesta.context['adminform'].form
        for campo in ('personas', 'sillas_extra', 'ocupada_desde'):
            self.assertNotIn(campo, formulario.fields)

    def test_no_se_ocupa_una_mesa_libre_desde_el_admin(self):
        mesa = Mesa.objects.create(numero=1, capacidad=4)
        respuesta = self._guardar_en_admin(mesa, personas=3, sillas_extra=1)
        self.assertEqual(respuesta.status_code, 302)
        mesa.refresh_from_db()
        self.assertEqual((mesa.personas, mesa.sillas_extra), (0, 0))
        self.assertIsNone(mesa.ocupada_desde)

    def test_no_se_libera_una_mesa_ocupada_desde_el_admin(self):
        mesa = Mesa.objects.create(numero=1, capacidad=4)
        ubicar_clientes(mesa, 2)
        mesa.refresh_from_db()
        hora = mesa.ocupada_desde
        respuesta = self._guardar_en_admin(mesa, personas=0)
        self.assertEqual(respuesta.status_code, 302)
        mesa.refresh_from_db()
        self.assertEqual(mesa.personas, 2)
        self.assertEqual(mesa.ocupada_desde, hora)

    def test_el_admin_sigue_editando_los_demas_campos(self):
        mesa = Mesa.objects.create(numero=1, capacidad=4)
        self.client.post(reverse('admin:mesas_mesa_change', args=[mesa.pk]), {
            'numero': 1, 'capacidad': 6, 'abierta': 'on', 'forma': 'cuadrada',
            'pos_x': mesa.pos_x, 'pos_y': mesa.pos_y,
        })
        mesa.refresh_from_db()
        self.assertEqual(mesa.capacidad, 6)


# Rutas del proyecto con y sin una pantalla "pedidos:crear" de prueba, para comprobar
# el enlace "Tomar pedido" sin depender de si Pedidos ya está integrado en la rama.
def _pantalla_de_pedido_de_prueba(request):
    return HttpResponse('pantalla de pedidos')


def _rutas_sin_pedidos():
    from config import urls as rutas_del_proyecto

    return [r for r in rutas_del_proyecto.urlpatterns if getattr(r, 'namespace', None) != 'pedidos']


class RutasConPedidos:
    urlpatterns = _rutas_sin_pedidos() + [path('pedidos/', include(
        ([
            path('nuevo/', _pantalla_de_pedido_de_prueba, name='crear'),
            path('cuenta/', _pantalla_de_pedido_de_prueba, name='cuenta'),
        ], 'pedidos')
    ))]


class RutasSinPedidos:
    urlpatterns = _rutas_sin_pedidos()


CON_PEDIDOS = override_settings(ROOT_URLCONF=RutasConPedidos)
SIN_PEDIDOS = override_settings(ROOT_URLCONF=RutasSinPedidos)


class EstadoOperativoTest(TestCase):

    def setUp(self):
        self.libre = Mesa.objects.create(numero=1, capacidad=4)
        self.ocupada = Mesa.objects.create(numero=2, capacidad=4)
        ubicar_clientes(self.ocupada, 3)
        self.cerrada = Mesa.objects.create(numero=3, capacidad=4, abierta=False)

    def test_estado_usa_la_regla_del_plano(self):
        self.assertEqual(self.libre.estado, 'libre')
        self.assertEqual(Mesa.objects.get(pk=self.ocupada.pk).estado, 'ocupada')
        self.assertEqual(self.cerrada.estado, 'cerrada')

    def test_salon_muestra_libre_ocupada_y_cerrada(self):
        respuesta = self.client.get(reverse('mesas:plano'))
        self.assertContains(respuesta, 'Libre (1)')
        self.assertContains(respuesta, 'Ocupada (1)')
        self.assertContains(respuesta, 'Cerrada (1)')

    def test_detalle_de_mesa_ocupada_muestra_las_personas(self):
        respuesta = self.client.get(reverse('mesas:detalle', args=[self.ocupada.pk]))
        self.assertContains(respuesta, '>Ocupada<')
        self.assertContains(respuesta, '<strong>Personas:</strong> 3')

    def test_detalle_de_mesa_libre_no_muestra_personas(self):
        respuesta = self.client.get(reverse('mesas:detalle', args=[self.libre.pk]))
        self.assertContains(respuesta, '>Libre<')
        self.assertNotContains(respuesta, 'Personas:')


class TomarPedidoDesdeMesasTest(TestCase):

    def setUp(self):
        self.libre = Mesa.objects.create(numero=1, capacidad=4)
        self.ocupada = Mesa.objects.create(numero=2, capacidad=4)
        ubicar_clientes(self.ocupada, 3)
        self.cerrada = Mesa.objects.create(numero=3, capacidad=4, abierta=False)

    @CON_PEDIDOS
    def test_ubicar_clientes_vuelve_al_plano_con_la_mesa_elegida(self):
        respuesta = self.client.post(reverse('mesas:ubicar', args=[self.libre.pk]), {
            'personas': 3, 'sillas_extra': 0,
        })
        self.assertRedirects(respuesta, reverse('mesas:plano') + f'?mesa={self.libre.pk}#salon')
        self.libre.refresh_from_db()
        self.assertEqual(self.libre.estado, 'ocupada')

    @CON_PEDIDOS
    def test_detalle_de_mesa_ocupada_ofrece_tomar_pedido(self):
        respuesta = self.client.get(reverse('mesas:detalle', args=[self.ocupada.pk]))
        self.assertContains(respuesta, 'Tomar pedido')
        self.assertContains(respuesta, f'href="/pedidos/nuevo/?mesa={self.ocupada.pk}"')

    @CON_PEDIDOS
    def test_mesa_libre_o_cerrada_no_ofrece_tomar_pedido(self):
        for mesa in (self.libre, self.cerrada):
            respuesta = self.client.get(reverse('mesas:detalle', args=[mesa.pk]))
            self.assertNotContains(respuesta, 'Tomar pedido')
            plano = self.client.get(reverse('mesas:plano') + f'?mesa={mesa.pk}')
            self.assertNotContains(plano, 'Tomar pedido')

    @CON_PEDIDOS
    def test_el_plano_conserva_tomar_pedido(self):
        respuesta = self.client.get(reverse('mesas:plano') + f'?mesa={self.ocupada.pk}')
        self.assertContains(respuesta, f'href="/pedidos/nuevo/?mesa={self.ocupada.pk}"')

    @SIN_PEDIDOS
    def test_sin_pedidos_integrado_las_pantallas_cargan_igual(self):
        detalle = self.client.get(reverse('mesas:detalle', args=[self.ocupada.pk]))
        self.assertEqual(detalle.status_code, 200)
        self.assertNotContains(detalle, 'Tomar pedido')
        plano = self.client.get(reverse('mesas:plano') + f'?mesa={self.ocupada.pk}')
        self.assertEqual(plano.status_code, 200)

    def test_el_boton_del_plano_dice_ubicar_clientes(self):
        respuesta = self.client.get(reverse('mesas:plano') + f'?mesa={self.libre.pk}')
        self.assertContains(respuesta, 'Ubicar clientes')
        self.assertNotContains(respuesta, 'Ubicar y tomar pedido')



class ArmadoSinSalirTest(TestCase):
    """Armar salón: se agrega, mueve y edita todo sin salir de la pantalla."""

    def setUp(self):
        self.mesa = Mesa.objects.create(numero=1, capacidad=4)

    def armar(self, **parametros):
        consulta = '&'.join(f'{clave}={valor}' for clave, valor in parametros.items())
        return self.client.get(reverse('mesas:armar') + (f'?{consulta}' if consulta else ''))

    def test_mover_vuelve_a_la_flecha_para_repetir_con_enter(self):
        respuesta = self.client.post(reverse('mesas:armar_mesa', args=[self.mesa.pk]), {'accion': 'abajo'})
        self.assertEqual(respuesta['Location'], reverse('mesas:armar') + f'?mesa={self.mesa.pk}#mover-abajo')
        pantalla = self.client.get(respuesta['Location'])
        self.assertContains(pantalla, 'id="mover-abajo"', count=1)
        self.assertNotContains(pantalla, 'role="status"')

    def test_mover_contra_otra_mesa_avisa_en_el_panel_y_conserva_la_flecha(self):
        Mesa.objects.create(numero=2, capacidad=4)
        respuesta = self.client.post(reverse('mesas:armar_mesa', args=[self.mesa.pk]), {'accion': 'derecha'}, follow=True)
        self.assertContains(respuesta, 'no puede ir ahí')
        self.assertContains(respuesta, 'role="status"')
        self.assertEqual(respuesta.redirect_chain[-1][0], reverse('mesas:armar') + f'?mesa={self.mesa.pk}#mover-derecha')

    def test_el_aviso_se_muestra_una_sola_vez(self):
        self.client.post(reverse('mesas:armar_mesa', args=[self.mesa.pk]), {'accion': 'forma-redonda'})
        self.assertContains(self.armar(mesa=self.mesa.pk), 'ahora es redonda')
        self.assertNotContains(self.armar(mesa=self.mesa.pk), 'ahora es redonda')

    def test_las_otras_acciones_vuelven_directo_al_plano(self):
        respuesta = self.client.post(reverse('mesas:armar_mesa', args=[self.mesa.pk]), {'accion': 'forma-larga'})
        self.assertEqual(respuesta['Location'], reverse('mesas:armar') + f'?mesa={self.mesa.pk}#controles')
        pantalla = self.armar()
        self.assertContains(pantalla, 'id="salon"')
        self.assertContains(pantalla, f'href="/mesas/salon/armar/?mesa={self.mesa.pk}#controles"')

    def test_agregar_mesa_la_pone_en_el_plano_y_la_deja_elegida(self):
        respuesta = self.client.post(reverse('mesas:nueva_en_plano'), {'forma': 'larga'})
        nueva = Mesa.objects.get(numero=2)
        self.assertEqual((nueva.forma, nueva.capacidad, nueva.abierta), ('larga', 6, True))
        self.assertTrue(nueva.en_plano)
        self.assertEqual(respuesta['Location'], reverse('mesas:armar') + f'?mesa={nueva.pk}#controles')
        pantalla = self.client.get(respuesta['Location'])
        self.assertContains(pantalla, 'Mesa 2 agregada')
        self.assertContains(pantalla, 'Guardar número, sillas y estado')

    def test_agregar_mesa_con_el_plano_lleno_no_la_crea(self):
        for numero in range(2, 60):
            mesa = Mesa.objects.create(numero=numero, capacidad=4)
            if not mesa.en_plano:
                mesa.delete()
                break
        cantidad = Mesa.objects.count()
        respuesta = self.client.post(reverse('mesas:nueva_en_plano'), {'forma': 'cuadrada'}, follow=True)
        self.assertEqual(Mesa.objects.count(), cantidad)
        self.assertContains(respuesta, 'No hay lugar libre en el plano')

    def test_agregar_mesa_con_forma_desconocida(self):
        respuesta = self.client.post(reverse('mesas:nueva_en_plano'), {'forma': 'triangular'}, follow=True)
        self.assertEqual(Mesa.objects.count(), 1)
        self.assertContains(respuesta, 'Elegí la forma de la mesa.')

    def test_guardar_datos_sin_salir_del_armado(self):
        respuesta = self.client.post(reverse('mesas:armar_datos', args=[self.mesa.pk]), {
            'numero': 7, 'capacidad': 6,
        })
        self.assertEqual(respuesta['Location'], reverse('mesas:armar') + f'?mesa={self.mesa.pk}#controles')
        self.mesa.refresh_from_db()
        self.assertEqual((self.mesa.numero, self.mesa.capacidad, self.mesa.abierta), (7, 6, False))
        self.assertContains(self.client.get(respuesta['Location']), 'Mesa 7 guardada. Seguís en el armado.')

    def test_guardar_datos_con_numero_repetido_muestra_el_error_en_el_armado(self):
        Mesa.objects.create(numero=2, capacidad=4)
        respuesta = self.client.post(reverse('mesas:armar_datos', args=[self.mesa.pk]), {
            'numero': 2, 'capacidad': 4, 'abierta': 'on',
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Ya existe una mesa con ese número.')
        self.assertContains(respuesta, '<h2 class="h4 fw-bold mb-1">Mesa 1</h2>', html=False)
        self.mesa.refresh_from_db()
        self.assertEqual(self.mesa.numero, 1)

    def test_no_se_cierra_una_mesa_con_clientes_desde_el_armado(self):
        ubicar_clientes(self.mesa, 3)
        respuesta = self.client.post(reverse('mesas:armar_datos', args=[self.mesa.pk]), {
            'numero': 1, 'capacidad': 4,
        })
        self.assertContains(respuesta, 'No se puede cerrar una mesa con clientes')
        self.mesa.refresh_from_db()
        self.assertTrue(self.mesa.abierta)

    def test_quitar_mesa_desde_el_armado_vuelve_al_armado(self):
        url = reverse('mesas:eliminar', args=[self.mesa.pk]) + '?desde=armar'
        confirmar = self.client.get(url)
        self.assertContains(confirmar, f'href="/mesas/salon/armar/?mesa={self.mesa.pk}#controles"')
        respuesta = self.client.post(url)
        self.assertEqual(respuesta['Location'], reverse('mesas:armar') + '#controles')
        self.assertFalse(Mesa.objects.exists())
        self.assertContains(self.armar(), 'Mesa 1 quitada del plano.')

    def test_quitar_mesa_ocupada_desde_el_armado_avisa(self):
        ubicar_clientes(self.mesa, 2)
        url = reverse('mesas:eliminar', args=[self.mesa.pk]) + '?desde=armar'
        respuesta = self.client.post(url, follow=True)
        self.assertTrue(Mesa.objects.exists())
        self.assertContains(respuesta, 'Primero liberala')

    def test_mover_un_elemento_tambien_marca_la_flecha(self):
        respuesta = self.client.post(reverse('mesas:nuevo_elemento'), {'tipo': 'columna'})
        elemento = ElementoPlano.objects.get()
        self.assertEqual(respuesta['Location'], reverse('mesas:armar') + f'?elemento={elemento.pk}#controles')
        respuesta = self.client.post(reverse('mesas:armar_elemento', args=[elemento.pk]), {'accion': 'izquierda'})
        self.assertEqual(respuesta['Location'], reverse('mesas:armar') + f'?elemento={elemento.pk}#mover-izquierda')

    def test_el_boton_final_dice_terminar_armado(self):
        pantalla = self.armar()
        self.assertContains(pantalla, 'Terminar armado')
        self.assertNotContains(pantalla, 'Listo, empezar el servicio')

    def test_en_el_servicio_el_aviso_tambien_va_al_panel(self):
        respuesta = self.client.post(reverse('mesas:ubicar', args=[self.mesa.pk]), {
            'personas': 9, 'sillas_extra': 0,
        })
        self.assertEqual(respuesta['Location'], reverse('mesas:plano') + f'?mesa={self.mesa.pk}#salon')
        pantalla = self.client.get(respuesta['Location'])
        self.assertContains(pantalla, 'role="status">Faltan')


class BarraDeFlechasTest(TestCase):
    """En el armado, las flechas están en una barra fija arriba del plano."""

    def setUp(self):
        self.mesa = Mesa.objects.create(numero=1, capacidad=4)

    def test_la_barra_esta_en_el_armado_aunque_no_haya_nada_elegido(self):
        respuesta = self.client.get(reverse('mesas:armar'))
        self.assertContains(respuesta, 'id="controles"', count=1)
        self.assertContains(respuesta, 'Tocá una mesa o un elemento del plano para moverlo.')
        self.assertNotContains(respuesta, 'id="mover-abajo"')

    def test_con_una_mesa_elegida_la_barra_tiene_las_flechas(self):
        respuesta = self.client.get(reverse('mesas:armar') + f'?mesa={self.mesa.pk}')
        self.assertContains(respuesta, 'Mover Mesa 1')
        for direccion in ('arriba', 'abajo', 'izquierda', 'derecha'):
            self.assertContains(respuesta, f'id="mover-{direccion}"', count=1)

    def test_en_el_servicio_no_hay_barra(self):
        servicio = self.client.get(reverse('mesas:plano') + f'?mesa={self.mesa.pk}')
        self.assertNotContains(servicio, 'id="controles"')
        self.assertContains(servicio, f'href="/mesas/salon/?mesa={self.mesa.pk}#salon"')

    def test_en_el_armado_todo_vuelve_al_mismo_lugar(self):
        respuesta = self.client.get(reverse('mesas:armar'))
        self.assertContains(respuesta, f'href="/mesas/salon/armar/?mesa={self.mesa.pk}#controles"')
        respuesta = self.client.post(reverse('mesas:nuevo_elemento'), {'tipo': 'columna'})
        self.assertTrue(respuesta['Location'].endswith('#controles'))
        elemento = ElementoPlano.objects.get()
        respuesta = self.client.post(reverse('mesas:armar_elemento', args=[elemento.pk]), {'accion': 'quitar'})
        self.assertEqual(respuesta['Location'], reverse('mesas:armar') + '#controles')

    def test_el_aviso_de_mover_aparece_en_la_barra_una_sola_vez(self):
        Mesa.objects.create(numero=2, capacidad=4)
        respuesta = self.client.post(
            reverse('mesas:armar_mesa', args=[self.mesa.pk]), {'accion': 'derecha'}, follow=True,
        )
        self.assertContains(respuesta, 'plano-barra-aviso--error', count=1)
        self.assertContains(respuesta, 'no puede ir ahí', count=1)


class VerCuentaDesdeMesasTest(TestCase):
    """Botón «Ver cuenta» al lado de «Tomar pedido», solo para mesas ocupadas."""

    def setUp(self):
        self.libre = Mesa.objects.create(numero=1, capacidad=4)
        self.ocupada = Mesa.objects.create(numero=2, capacidad=4)
        ubicar_clientes(self.ocupada, 3)
        self.cerrada = Mesa.objects.create(numero=3, capacidad=4, abierta=False)

    @CON_PEDIDOS
    def test_mesa_ocupada_ofrece_ver_cuenta_en_el_detalle_y_en_el_plano(self):
        enlace = f'href="/pedidos/cuenta/?mesa={self.ocupada.pk}"'
        detalle = self.client.get(reverse('mesas:detalle', args=[self.ocupada.pk]))
        self.assertContains(detalle, enlace)
        self.assertContains(detalle, 'Ver cuenta')
        plano = self.client.get(reverse('mesas:plano') + f'?mesa={self.ocupada.pk}')
        self.assertContains(plano, enlace)

    @CON_PEDIDOS
    def test_mesa_libre_o_cerrada_no_ofrece_ver_cuenta(self):
        for mesa in (self.libre, self.cerrada):
            self.assertNotContains(self.client.get(reverse('mesas:detalle', args=[mesa.pk])), 'Ver cuenta')
            self.assertNotContains(self.client.get(reverse('mesas:plano') + f'?mesa={mesa.pk}'), 'Ver cuenta')

    @SIN_PEDIDOS
    def test_sin_la_cuenta_de_pedidos_las_pantallas_cargan_igual(self):
        detalle = self.client.get(reverse('mesas:detalle', args=[self.ocupada.pk]))
        self.assertEqual(detalle.status_code, 200)
        self.assertNotContains(detalle, 'Ver cuenta')
        plano = self.client.get(reverse('mesas:plano') + f'?mesa={self.ocupada.pk}')
        self.assertEqual(plano.status_code, 200)
        self.assertNotContains(plano, 'Ver cuenta')

    def test_con_las_rutas_reales_el_boton_lleva_a_la_cuenta(self):
        respuesta = self.client.get(reverse('mesas:detalle', args=[self.ocupada.pk]))
        self.assertContains(respuesta, f'href="{reverse("pedidos:cuenta")}?mesa={self.ocupada.pk}"')
        cuenta = self.client.get(reverse('pedidos:cuenta') + f'?mesa={self.ocupada.pk}')
        self.assertEqual(cuenta.status_code, 200)


class ResumenDeLaMesaTest(TestCase):
    """El panel del salón resume la mesa ocupada: personas, apertura, pedido y total."""

    def setUp(self):
        from decimal import Decimal
        from platos.models import Plato
        from pedidos.servicios import crear_pedidos
        self.mesa = Mesa.objects.create(numero=4, capacidad=4)
        ubicar_clientes(self.mesa, 3)
        self.mesa.refresh_from_db()
        categoria = Plato.CATEGORIAS[0][0]
        bife = Plato.objects.create(nombre='Bife de chorizo', categoria=categoria, precio=Decimal('31000'))
        agua = Plato.objects.create(nombre='Agua con gas', categoria=categoria, precio=Decimal('4000'))
        crear_pedidos(self.mesa, {bife.pk: 1, agua.pk: 2})

    def ver(self, mesa):
        return self.client.get(reverse('mesas:plano') + f'?mesa={mesa.pk}')

    def test_muestra_estado_personas_y_apertura(self):
        respuesta = self.ver(self.mesa)
        self.assertContains(respuesta, '>Ocupada</span>')
        self.assertContains(respuesta, '3 personas')
        self.assertContains(respuesta, 'Apertura: ')
        self.assertContains(respuesta, ' min</span>')

    def test_tiempo_en_horas_cuando_pasa_la_hora(self):
        from datetime import timedelta
        from django.utils import timezone
        Mesa.objects.filter(pk=self.mesa.pk).update(ocupada_desde=timezone.now() - timedelta(minutes=65))
        self.assertContains(self.ver(self.mesa), '1 h 05 min')

    def test_muestra_lo_que_pidio_y_el_total(self):
        respuesta = self.ver(self.mesa)
        self.assertContains(respuesta, 'Resumen de pedido')
        self.assertContains(respuesta, 'Bife de chorizo')
        self.assertContains(respuesta, '2x')
        self.assertContains(respuesta, '$ 39.000')

    def test_mesa_ocupada_sin_pedidos(self):
        otra = Mesa.objects.create(numero=5, capacidad=2)
        ubicar_clientes(otra, 2)
        self.assertContains(self.ver(otra), 'Todavía no pidieron nada.')

    def test_pedidos_de_una_visita_anterior_no_aparecen(self):
        from mesas.servicios import liberar_mesa
        liberar_mesa(self.mesa)
        ubicar_clientes(self.mesa, 2)
        respuesta = self.ver(self.mesa)
        self.assertNotContains(respuesta, 'Bife de chorizo')
        self.assertContains(respuesta, 'Todavía no pidieron nada.')

    def test_sin_la_app_pedidos_el_salon_se_ve_igual(self):
        import sys
        from unittest import mock
        with mock.patch.dict(sys.modules, {'pedidos.servicios': None}):
            respuesta = self.ver(self.mesa)
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotContains(respuesta, 'Resumen de pedido')
        self.assertContains(respuesta, '3 personas')

    def test_mesa_libre_no_muestra_resumen(self):
        libre = Mesa.objects.create(numero=6, capacidad=4)
        self.assertNotContains(self.ver(libre), 'Resumen de pedido')


class ResumenDeLaMesaCasosTest(TestCase):
    """Casos límite del resumen: otro día, sillas extra, sin precio, nombres largos, muchas líneas."""

    def setUp(self):
        from decimal import Decimal
        from platos.models import Plato
        self.Decimal = Decimal
        self.Plato = Plato
        self.mesa = Mesa.objects.create(numero=8, capacidad=4)
        ubicar_clientes(self.mesa, 5, 1)
        self.mesa.refresh_from_db()
        self.categoria = Plato.CATEGORIAS[0][0]

    def pedir(self, nombre, cantidad=1, precio='1000'):
        from pedidos.models import Pedido
        plato = self.Plato.objects.create(nombre=nombre, categoria=self.categoria, precio=self.Decimal('1000'))
        return Pedido.objects.create(
            mesa=self.mesa, ocupada_desde=self.mesa.ocupada_desde, plato=plato, cantidad=cantidad,
            precio_unitario=None if precio is None else self.Decimal(precio),
        )

    def ver(self):
        return self.client.get(reverse('mesas:plano') + f'?mesa={self.mesa.pk}')

    def test_sillas_extra_aparecen(self):
        self.assertContains(self.ver(), '5 personas · cuadrada, 4 sillas + 1 extra')

    def test_apertura_de_otro_dia_muestra_la_fecha(self):
        from datetime import timedelta
        from django.utils import timezone
        hace_dos_dias = timezone.now() - timedelta(days=2)
        Mesa.objects.filter(pk=self.mesa.pk).update(ocupada_desde=hace_dos_dias)
        esperado = timezone.localtime(hace_dos_dias).strftime('%d/%m %H:%M')
        respuesta = self.ver()
        self.assertContains(respuesta, f'Apertura: {esperado}')
        self.assertContains(respuesta, ' h ')

    def test_apertura_de_hoy_muestra_solo_la_hora(self):
        from django.utils import timezone
        esperado = timezone.localtime(self.mesa.ocupada_desde).strftime('%H:%M')
        self.assertContains(self.ver(), f'Apertura: {esperado}</span>')

    def test_plato_sin_precio_avisa(self):
        self.pedir('Locro', precio=None)
        self.pedir('Flan', precio='2500')
        respuesta = self.ver()
        self.assertContains(respuesta, 'Sin precio')
        self.assertContains(respuesta, 'Hay platos sin precio')
        self.assertContains(respuesta, '$ 2.500')

    def test_muchas_lineas_y_nombres_largos(self):
        largo = 'Milanesa napolitana de pollo o ternera con papas fritas y ensalada mixta'
        self.pedir(largo, cantidad=3, precio='23500')
        for numero in range(12):
            self.pedir(f'Bebida {numero}', precio='4000')
        respuesta = self.ver()
        self.assertContains(respuesta, largo)
        self.assertContains(respuesta, '3x')
        self.assertContains(respuesta, '$ 70.500')
        self.assertContains(respuesta, '$ 118.500')  # 70.500 + 12 x 4.000

    def test_liberada_y_vuelta_a_ocupar_empieza_de_cero(self):
        from mesas.servicios import liberar_mesa
        self.pedir('Flan', precio='2500')
        liberar_mesa(self.mesa)
        ubicar_clientes(self.mesa, 2)
        respuesta = self.ver()
        self.assertNotContains(respuesta, 'Flan')
        self.assertContains(respuesta, 'Todavía no pidieron nada.')

    def test_mesa_cerrada_y_libre_no_cambian(self):
        cerrada = Mesa.objects.create(numero=9, capacidad=2, abierta=False)
        libre = Mesa.objects.create(numero=10, capacidad=2)
        r1 = self.client.get(reverse('mesas:plano') + f'?mesa={cerrada.pk}')
        r2 = self.client.get(reverse('mesas:plano') + f'?mesa={libre.pk}')
        self.assertContains(r1, 'Esta mesa está cerrada')
        self.assertNotContains(r1, '>Ocupada</span>')
        self.assertContains(r2, 'Ubicar clientes')
        self.assertNotContains(r2, 'Resumen de pedido')

    def test_mesa_inexistente_no_rompe(self):
        respuesta = self.client.get(reverse('mesas:plano') + '?mesa=99999')
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotContains(respuesta, 'Resumen de pedido')

    def test_el_estilo_se_pide_con_version(self):
        self.assertContains(self.ver(), 'mesas/plano.css?v=2')
