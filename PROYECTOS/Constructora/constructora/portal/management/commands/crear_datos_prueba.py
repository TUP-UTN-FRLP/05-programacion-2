from datetime import date
from decimal import Decimal
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from obras.models import Edificio, Pago, Unidad
from usuarios.models import Comprador


class Command(BaseCommand):
    help = 'Puebla la base de datos con edificios, compradores, unidades y pagos de prueba.'

    def handle(self, *args, **options):
        if Edificio.objects.exists():
            self.stdout.write(self.style.WARNING('Ya existen datos cargados. No se realizaron cambios.'))
            return

        c1 = Comprador.objects.create(
            nombre='Martín Ríos',
            dni='34.812.901',
            email='martin.rios@gmail.com',
            telefono='+54 9 299 455-1209',
        )
        Comprador.objects.create(
            nombre='Sofía Peralta',
            dni='37.104.552',
            email='sofia.peralta@hotmail.com',
            telefono='+54 9 299 518-4420',
        )

        ed1 = Edificio.objects.create(
            nombre='Edificio Confluencia · Neuquén',
            ubicacion='Santa Fe 640, Neuquén',
            entrega_estimada='2027-12-01',
        )
        u1 = Unidad.objects.create(
            edificio=ed1,
            comprador=c1,
            piso=4,
            depto='B',
            tipologia='2 Ambientes con Balcón',
            superficie_cubierta=60,
            superficie_balcon=5,
            precio_usd=96000,
            anticipo_pct=30,
            cuotas_totales=48,
            fecha_inicio_pagos=date(2025, 1, 10),
            ultimo_certificado=date(2026, 11, 1),
            av_obra_gris=100,
            av_instalaciones=75,
            av_interior=40,
            av_terminaciones=10,
        )
        Unidad.objects.create(
            edificio=ed1,
            piso=5,
            depto='A',
            tipologia='2 Ambientes al frente',
            superficie_cubierta=62,
            superficie_balcon=4,
            precio_usd=102000,
            ultimo_certificado=date(2026, 11, 1),
            av_obra_gris=100,
            av_instalaciones=50,
        )

        for n in range(1, 4):
            pago = Pago(
                unidad=u1,
                numero_cuota=n,
                fecha_pago=date(2025, n, 10),
                monto_usd=Decimal(str(u1.valor_cuota_usd)),
            )
            pago.comprobante.save(f'recibo_cuota_{n}.txt', ContentFile(f'Recibo prueba cuota #{n}'), save=False)
            pago.save()

        ed_arch = Edificio.objects.create(
            nombre='Residencias del Valle',
            ubicacion='Cipolletti',
            entrega_estimada='2024-10-01',
        )
        Unidad.objects.create(
            edificio=ed_arch,
            piso=1,
            depto='A',
            superficie_cubierta=55,
            superficie_balcon=4,
            precio_usd=85000,
            ultimo_certificado=date(2024, 10, 1),
            av_obra_gris=100,
            av_instalaciones=100,
            av_interior=100,
            av_terminaciones=100,
        )
        ed_arch.actualizar_estado_automatico()
        ed_arch.archivar()
        self.stdout.write(self.style.SUCCESS('¡Datos de prueba creados correctamente!'))
