from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from propietarios.models import Propietario
from unidades.models import Unidad

from . import servicios
from .models import Expensa, Gasto, ItemExpensa

OTROS = Gasto.Categoria.OTROS


def gasto(mes=3, anio=2026, categoria=Gasto.Categoria.AGUA, monto='1000', descripcion=''):
    return Gasto.objects.create(
        mes=mes, anio=anio, categoria=categoria, monto=Decimal(monto), descripcion=descripcion,
    )


class GastosTestCase(TestCase):
    """Tres unidades con porcentajes que fuerzan redondeo: 33,33 + 33,33 + 33,34 = 100."""

    def setUp(self):
        titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        self.u1 = Unidad.objects.create(piso=0, depto='A', porcentaje=Decimal('33.33'), titular=titular)
        self.u2 = Unidad.objects.create(piso=1, depto='A', porcentaje=Decimal('33.33'), titular=titular)
        self.u3 = Unidad.objects.create(piso=2, depto='A', porcentaje=Decimal('33.34'), titular=titular)


class GastoModeloTests(TestCase):
    def test_otros_sin_descripcion_falla(self):
        for descripcion in ('', '   '):
            with self.subTest(descripcion=descripcion):
                nuevo = Gasto(mes=3, anio=2026, categoria=OTROS, monto=Decimal('10'), descripcion=descripcion)
                with self.assertRaises(ValidationError) as error:
                    nuevo.full_clean()
                self.assertIn('descripcion', error.exception.message_dict)

    def test_otros_con_descripcion_es_valido(self):
        Gasto(mes=3, anio=2026, categoria=OTROS, monto=Decimal('10'),
              descripcion='Reparación del portón').full_clean()

    def test_las_demas_categorias_no_piden_descripcion(self):
        Gasto(mes=3, anio=2026, categoria=Gasto.Categoria.LUZ, monto=Decimal('10')).full_clean()

    def test_monto_cero_o_negativo_falla(self):
        for monto in ('0', '0.00', '-1', '-0.01'):
            with self.subTest(monto=monto):
                with self.assertRaises(ValidationError) as error:
                    Gasto(mes=3, anio=2026, categoria=Gasto.Categoria.AGUA, monto=Decimal(monto)).full_clean()
                self.assertIn('monto', error.exception.message_dict)

    def test_puede_haber_varios_de_la_misma_categoria_en_un_mes(self):
        gasto(categoria=Gasto.Categoria.MANTENIMIENTO)
        gasto(categoria=Gasto.Categoria.MANTENIMIENTO)
        self.assertEqual(Gasto.objects.filter(mes=3, anio=2026).count(), 2)

    def test_concepto(self):
        self.assertEqual(gasto(categoria=Gasto.Categoria.ADMINISTRACION).concepto, 'Administración')
        self.assertEqual(gasto(categoria=OTROS, descripcion='Portón').concepto, 'Otros — Portón')

    def test_item_admite_monto_cero(self):
        titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        unidad = Unidad.objects.create(piso=0, depto='A', porcentaje=1, titular=titular)
        expensa = Expensa.objects.create(unidad=unidad, mes=3, anio=2026, monto=1)
        ItemExpensa(expensa=expensa, categoria='agua', monto_gasto=Decimal('0.01'),
                    porcentaje=Decimal('1'), monto=Decimal('0.00')).full_clean()


class RepartirEntreGastosTests(TestCase):
    def test_reparte_los_centavos_por_mayor_resto(self):
        # 3 gastos de $0,01 al 50%: cada uno "vale" 0,005; la expensa es 0,02.
        partes = servicios.repartir_entre_gastos([Decimal('0.01')] * 3, Decimal('50'), Decimal('0.02'))
        self.assertEqual(partes, [Decimal('0.01'), Decimal('0.01'), Decimal('0.00')])

    def test_la_suma_es_exacta_en_muchos_casos(self):
        montos = [Decimal(m) for m in ('100.01', '33.33', '0.05', '12345.67', '0.01', '999.99')]
        total = sum(montos, Decimal('0'))
        for porcentaje in ('33.33', '33.34', '12.50', '0.01', '7.77', '99.99', '100'):
            with self.subTest(porcentaje=porcentaje):
                monto = servicios.calcular_monto(total, Decimal(porcentaje))
                partes = servicios.repartir_entre_gastos(montos, Decimal(porcentaje), monto)
                self.assertEqual(sum(partes), monto)
                self.assertTrue(all(isinstance(p, Decimal) and p >= 0 for p in partes))


class GenerarConDetalleTests(GastosTestCase):
    def setUp(self):
        super().setUp()
        # Importes que, al 33,33%, no dan centavos justos.
        gasto(categoria=Gasto.Categoria.AGUA, monto='100.01')
        gasto(categoria=Gasto.Categoria.LUZ, monto='33.33')
        gasto(categoria=Gasto.Categoria.LIMPIEZA, monto='0.05')
        gasto(categoria=OTROS, monto='1234.57', descripcion='Reparación del portón')
        gasto(mes=4, monto='999')                       # de otro período: no entra

    def test_cada_expensa_suma_exactamente_sus_items(self):
        resultado = servicios.generar_expensas_del_mes(3, 2026)
        self.assertEqual(len(resultado.creadas), 3)
        for expensa in Expensa.objects.all():
            with self.subTest(unidad=str(expensa.unidad)):
                items = list(expensa.items.all())
                self.assertEqual(len(items), 4)
                self.assertEqual(sum(item.monto for item in items), expensa.monto)

    def test_el_monto_se_calcula_como_antes_sobre_el_total_de_gastos(self):
        servicios.generar_expensas_del_mes(3, 2026)
        total = Decimal('100.01') + Decimal('33.33') + Decimal('0.05') + Decimal('1234.57')
        for unidad in (self.u1, self.u2, self.u3):
            self.assertEqual(unidad.expensas.get().monto, servicios.calcular_monto(total, unidad.porcentaje))

    def test_los_items_copian_los_datos_del_gasto_y_el_porcentaje(self):
        servicios.generar_expensas_del_mes(3, 2026)
        otros = self.u3.expensas.get().items.get(categoria=OTROS)
        self.assertEqual(otros.descripcion, 'Reparación del portón')
        self.assertEqual(otros.monto_gasto, Decimal('1234.57'))
        self.assertEqual(otros.porcentaje, Decimal('33.34'))

    def test_cambiar_el_porcentaje_no_altera_el_detalle_emitido(self):
        servicios.generar_expensas_del_mes(3, 2026)
        expensa = self.u1.expensas.get()
        antes = list(expensa.items.values_list('porcentaje', 'monto', 'monto_gasto'))
        self.u1.porcentaje = Decimal('10')
        self.u1.save()
        self.assertEqual(list(expensa.items.values_list('porcentaje', 'monto', 'monto_gasto')), antes)
        expensa.refresh_from_db()
        self.assertEqual(sum(i.monto for i in expensa.items.all()), expensa.monto)

    def test_cambiar_un_gasto_de_otro_periodo_no_altera_el_detalle(self):
        servicios.generar_expensas_del_mes(3, 2026)
        Gasto.objects.filter(mes=4).update(monto=1)
        self.assertEqual(ItemExpensa.objects.filter(monto_gasto=Decimal('999')).count(), 0)
        self.assertEqual(ItemExpensa.objects.count(), 12)

    def test_si_falla_no_quedan_expensas_ni_items(self):
        Unidad.objects.filter(pk=self.u3.pk).update(porcentaje=Decimal('99.99'))
        Unidad.objects.filter(pk=self.u1.pk).update(porcentaje=Decimal('0.01'))
        gasto(monto='99999999.99')
        gasto(monto='99999999.99')                      # ~200 millones: la de 99,99% no entra
        with self.assertRaises(ValidationError):
            servicios.generar_expensas_del_mes(3, 2026)
        self.assertEqual(Expensa.objects.count(), 0)
        self.assertEqual(ItemExpensa.objects.count(), 0)

    def test_detalle_de_expensa(self):
        servicios.generar_expensas_del_mes(3, 2026)
        detalle = servicios.detalle_de_expensa(self.u1.expensas.get())
        self.assertEqual(len(detalle.items), 4)
        self.assertEqual(detalle.total_edificio, Decimal('1367.96'))
        self.assertEqual(detalle.porcentaje, Decimal('33.33'))


class GenerarSinGastosTests(GastosTestCase):
    def test_falla_y_no_crea_nada(self):
        with self.assertRaisesMessage(ValidationError, 'No hay gastos cargados'):
            servicios.generar_expensas_del_mes(3, 2026)
        self.assertEqual(Expensa.objects.count(), 0)
        self.assertEqual(ItemExpensa.objects.count(), 0)


class GastosBloqueadosTests(GastosTestCase):
    def setUp(self):
        super().setUp()
        self.agua = gasto(categoria=Gasto.Categoria.AGUA, monto='3000')
        self.otro_mes = gasto(mes=4, monto='500')

    def emitir(self):
        servicios.generar_expensas_del_mes(3, 2026)

    def test_periodo_sin_expensas_esta_abierto(self):
        self.assertFalse(servicios.periodo_emitido(3, 2026))
        servicios.guardar_gasto(Gasto(mes=3, anio=2026, categoria='luz', monto=Decimal('1')))

    def test_una_expensa_manual_sin_detalle_no_bloquea_los_gastos(self):
        servicios.crear_expensa(self.u1, 3, 2026, Decimal('100'))
        self.assertFalse(servicios.periodo_emitido(3, 2026))
        servicios.guardar_gasto(Gasto(mes=3, anio=2026, categoria='luz', monto=Decimal('1')))
        self.agua.monto = Decimal('1')
        servicios.guardar_gasto(self.agua)
        servicios.eliminar_gasto(self.agua)

    def test_despues_de_emitir_no_se_agrega(self):
        self.emitir()
        self.assertTrue(servicios.periodo_emitido(3, 2026))
        with self.assertRaisesMessage(ValidationError, 'ya se generaron'):
            servicios.guardar_gasto(Gasto(mes=3, anio=2026, categoria='luz', monto=Decimal('1')))
        self.assertEqual(Gasto.objects.filter(mes=3).count(), 1)

    def test_despues_de_emitir_no_se_edita(self):
        self.emitir()
        self.agua.monto = Decimal('1')
        with self.assertRaises(ValidationError):
            servicios.guardar_gasto(self.agua)
        self.agua.refresh_from_db()
        self.assertEqual(self.agua.monto, Decimal('3000'))

    def test_no_se_puede_sacar_un_gasto_de_un_periodo_emitido(self):
        self.emitir()
        self.agua.mes = 5                              # el período nuevo está abierto...
        with self.assertRaises(ValidationError):       # ...pero el original no
            servicios.guardar_gasto(self.agua)
        self.agua.refresh_from_db()
        self.assertEqual(self.agua.mes, 3)

    def test_no_se_puede_mover_un_gasto_a_un_periodo_emitido(self):
        self.emitir()
        self.otro_mes.mes = 3
        with self.assertRaises(ValidationError):
            servicios.guardar_gasto(self.otro_mes)

    def test_despues_de_emitir_no_se_elimina(self):
        self.emitir()
        with self.assertRaises(ValidationError):
            servicios.eliminar_gasto(self.agua)
        self.assertTrue(Gasto.objects.filter(pk=self.agua.pk).exists())

    def test_otro_periodo_sigue_abierto(self):
        self.emitir()
        self.otro_mes.monto = Decimal('600')
        servicios.guardar_gasto(self.otro_mes)
        servicios.eliminar_gasto(self.otro_mes)

    def test_al_eliminar_las_expensas_impagas_el_periodo_se_reabre(self):
        self.emitir()
        for expensa in Expensa.objects.all():
            servicios.eliminar_expensa(expensa)        # borra también sus ítems
        self.assertEqual(ItemExpensa.objects.count(), 0)
        self.assertFalse(servicios.periodo_emitido(3, 2026))


class ExpensaConDetalleTests(GastosTestCase):
    def setUp(self):
        super().setUp()
        gasto(monto='3000')
        servicios.generar_expensas_del_mes(3, 2026)
        self.con_detalle = self.u1.expensas.get()
        self.manual = servicios.crear_expensa(self.u1, 4, 2026, Decimal('100'))
        self.pagada = Expensa.objects.create(
            unidad=self.u1, mes=2, anio=2026, monto=Decimal('50'), pagada=True, fecha_pago=date(2026, 2, 10),
        )

    def test_actualizar_una_con_detalle_falla(self):
        self.con_detalle.monto = Decimal('1')
        with self.assertRaisesMessage(ValidationError, 'detalle de gastos'):
            servicios.actualizar_expensa(self.con_detalle)
        self.con_detalle.refresh_from_db()
        self.assertEqual(self.con_detalle.monto, Decimal('999.90'))

    def test_validar_cambios_con_detalle(self):
        for campo in ('unidad', 'mes', 'anio', 'monto'):
            with self.subTest(campo=campo):
                with self.assertRaises(ValidationError):
                    servicios.validar_cambios_expensa(self.con_detalle, [campo])
        # Registrar el pago sí se puede.
        servicios.validar_cambios_expensa(self.con_detalle, ['pagada', 'fecha_pago'])

    def test_una_manual_impaga_se_puede_cambiar(self):
        servicios.validar_cambios_expensa(self.manual, ['monto', 'mes'])

    def test_una_pagada_no_cambia_nada(self):
        for campos in (['monto'], ['pagada'], ['pagada', 'fecha_pago'], ['fecha_pago']):
            with self.subTest(campos=campos):
                with self.assertRaisesMessage(ValidationError, 'pagada'):
                    servicios.validar_cambios_expensa(self.pagada, campos)

    def test_sin_cambios_no_hay_error(self):
        servicios.validar_cambios_expensa(self.pagada, [])

    def test_mira_lo_guardado_y_no_lo_que_viene_del_formulario(self):
        self.pagada.pagada = False                     # como si el form la desmarcara
        with self.assertRaises(ValidationError):
            servicios.validar_cambios_expensa(self.pagada, ['pagada'])

    def test_eliminar_impaga_con_detalle_borra_sus_items(self):
        servicios.eliminar_expensa(self.con_detalle)
        self.assertFalse(ItemExpensa.objects.filter(expensa_id=self.con_detalle.pk).exists())

    def test_detalle_de_una_manual_no_tiene_porcentaje(self):
        detalle = servicios.detalle_de_expensa(self.manual)
        self.assertEqual(detalle.items, [])
        self.assertIsNone(detalle.porcentaje)
        self.assertIsNone(detalle.total_edificio)
