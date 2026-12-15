from datetime import date
from decimal import Decimal
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from obras.forms import AvanceUnidadForm, UnidadForm
from obras.models import Edificio, Pago, Unidad
from usuarios.forms import CompradorForm
from usuarios.models import Comprador


class ConstructoraNegocioTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='admin_test', password='secret123')
        self.edificio = Edificio.objects.create(
            nombre='Torre Centro',
            ubicacion='Av. Central 100',
            entrega_estimada='2027-12-01',
        )
        self.comprador = Comprador.objects.create(
            nombre='Martín Ríos',
            dni='34.812.901',
            email='martin.rios@gmail.com',
        )
        self.unidad = Unidad.objects.create(
            edificio=self.edificio,
            comprador=self.comprador,
            piso=4,
            depto='B',
            superficie_cubierta=60,
            superficie_balcon=5,
            precio_usd=100000,
            anticipo_pct=30,
            cuotas_totales=70,
            fecha_inicio_pagos=date(2025, 1, 10),
            av_obra_gris=100,
            av_instalaciones=50,
        )

    def test_avance_unidad_y_promedio_edificio(self):
        self.assertEqual(self.unidad.avance_obra, 52.5)
        self.assertEqual(self.edificio.avance_total, 52.5)

    def test_edificio_pasa_a_finalizado_al_100(self):
        self.unidad.av_instalaciones = 100
        self.unidad.av_interior = 100
        self.unidad.av_terminaciones = 100
        self.unidad.save()
        self.edificio.actualizar_estado_automatico()
        self.edificio.refresh_from_db()
        self.assertEqual(self.edificio.estado, Edificio.ESTADO_FINALIZADO)

    def test_solo_finalizado_puede_archivarse(self):
        with self.assertRaises(ValidationError):
            self.edificio.archivar()

    def test_no_permite_retroceder_avance(self):
        form = AvanceUnidadForm(
            data={
                'av_obra_gris': 80,
                'av_instalaciones': 50,
                'av_interior': 0,
                'av_terminaciones': 0,
                'fecha_certificado': '2026-11-10',
            },
            instance=self.unidad,
        )
        self.assertFalse(form.is_valid())
        self.assertIn('av_obra_gris', form.errors)

    def test_calculo_financiero_con_pago_real(self):
        archivo = SimpleUploadedFile('recibo.pdf', b'%PDF-1.4 test', content_type='application/pdf')
        Pago.objects.create(
            unidad=self.unidad,
            numero_cuota=1,
            fecha_pago=date(2026, 11, 10),
            monto_usd=Decimal('1000.00'),
            comprobante=archivo,
        )
        self.assertEqual(self.unidad.monto_pagado_usd, 31000.0)
        self.assertEqual(self.unidad.porcentaje_pagado, 31.0)

    def test_backoffice_requiere_login_y_portal_uuid_es_publico(self):
        self.assertEqual(self.client.get(reverse('portal:inicio')).status_code, 302)
        self.assertEqual(self.client.get(reverse('obras:panel')).status_code, 302)
        self.assertEqual(self.client.get(reverse('usuarios:lista')).status_code, 302)
        res_portal = self.client.get(reverse('portal:detalle_unidad', args=[self.unidad.token_acceso]))
        self.assertEqual(res_portal.status_code, 200)
        self.assertContains(res_portal, 'Piso 4 · Depto B')
        self.assertNotContains(res_portal, 'Volver al portal')
        self.assertNotContains(res_portal, 'Acceso Constructora')
        self.assertNotContains(res_portal, 'href="/"')

    def test_comprador_con_unidad_no_puede_eliminarse(self):
        self.assertFalse(self.comprador.puede_eliminarse())

    def test_unidad_form_sin_campos_de_contrato_y_precio_con_miles(self):
        form = UnidadForm(data={
            'edificio': self.edificio.pk,
            'piso': '7',
            'depto': 'a',
            'tipologia': '2 ambientes',
            'superficie_cubierta': '58',
            'precio_usd': '96.000',
        })
        self.assertNotIn('anticipo_pct', form.fields)
        self.assertNotIn('cuotas_totales', form.fields)
        self.assertNotIn('fecha_inicio_pagos', form.fields)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['precio_usd'], 96000)

    def test_filtro_por_piso_y_entrega_estimada_texto(self):
        self.assertEqual(self.edificio.entrega_estimada_texto, '01/12/2027')
        Unidad.objects.create(
            edificio=self.edificio,
            piso=9,
            depto='A',
            superficie_cubierta=50,
            precio_usd=80000,
        )
        self.client.force_login(self.user)
        res = self.client.get(reverse('obras:panel'), {'piso': '4'})
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Piso 4 · Depto B')
        self.assertNotContains(res, 'Piso 9 · Depto A')
        res_cargar = self.client.get(reverse('obras:cargar'), {'piso': '9'})
        self.assertEqual(res_cargar.status_code, 200)
        self.assertContains(res_cargar, 'Piso 9 · Depto A')

    def test_pagina_404_personalizada(self):
        with self.settings(DEBUG=False, ALLOWED_HOSTS=['testserver', '127.0.0.1']):
            res = self.client.get('/ruta-que-no-existe/')
        self.assertEqual(res.status_code, 404)
        self.assertContains(res, 'Página no encontrada', status_code=404)
        self.assertNotContains(res, 'Edificios y Unidades', status_code=404)

    def test_comprador_nombre_no_acepta_numeros(self):
        form_malo = CompradorForm(data={
            'nombre': 'Juan Perez 123',
            'dni': '35.000.111',
            'email': 'juan@example.com',
        })
        self.assertFalse(form_malo.is_valid())
        self.assertIn('nombre', form_malo.errors)

        form_ok = CompradorForm(data={
            'nombre': 'Estudio Neuquén S.R.L.',
            'dni': '30-71548299-8',
            'email': 'estudio@example.com',
        })
        self.assertTrue(form_ok.is_valid(), form_ok.errors)

    def test_validacion_dni_y_cuit(self):
        # DNI válido (7 y 8 dígitos)
        for dni_val in ('7.123.456', '34.812.905'):
            f = CompradorForm(data={'nombre': 'Ana López', 'dni': dni_val, 'email': 'ana@example.com'})
            self.assertTrue(f.is_valid(), f.errors)

        # CUIT válido (Módulo 11 correcto)
        f_cuit_ok = CompradorForm(data={'nombre': 'Constructora Sur S.A.', 'dni': '20-34812901-6', 'email': 'sur@example.com'})
        self.assertTrue(f_cuit_ok.is_valid(), f_cuit_ok.errors)

        # Casos inválidos: longitud incorrecta, letras o dígito verificador erróneo
        for malo in ('12345', '123456789', '34A812901', '30-71548299-1'):
            f_bad = CompradorForm(data={'nombre': 'Ana López', 'dni': malo, 'email': 'ana@example.com'})
            self.assertFalse(f_bad.is_valid(), f'Debía rechazar {malo}')
            self.assertIn('dni', f_bad.errors)
