from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from productos.models import Categoria, MovimientoStock, Producto, VarianteProducto


STOCK_INICIAL = 10
OBSERVACION_STOCK = 'Stock inicial del catálogo de demostración.'


CATALOGO = [
    {
        'nombre': 'Remera básica de algodón',
        'categoria': 'REMERA',
        'descripcion': 'Remera básica de algodón, corte clásico.',
        'precio_compra': '7000.00',
        'precio_venta': '15000.00',
        'variantes': [
            ('REM-BAS-S-NEG', 'S', 'Negro'),
            ('REM-BAS-M-BLA', 'M', 'Blanco'),
        ],
    },
    {
        'nombre': 'Remera estampada urbana',
        'categoria': 'REMERA',
        'descripcion': 'Remera de algodón con estampa frontal.',
        'precio_compra': '8000.00',
        'precio_venta': '18000.00',
        'variantes': [
            ('REM-EST-M-NEG', 'M', 'Negro'),
            ('REM-EST-L-BLA', 'L', 'Blanco'),
            ('REM-EST-XL-GRI', 'XL', 'Gris'),
        ],
    },
    {
        'nombre': 'Buzo canguro clásico',
        'categoria': 'BUZO',
        'descripcion': 'Buzo de frisa con capucha y bolsillo frontal.',
        'precio_compra': '18000.00',
        'precio_venta': '36000.00',
        'variantes': [
            ('BUZ-CAN-M-GRI', 'M', 'Gris'),
            ('BUZ-CAN-L-NEG', 'L', 'Negro'),
            ('BUZ-CAN-XL-AZU', 'XL', 'Azul'),
        ],
    },
    {
        'nombre': 'Campera rompeviento liviana',
        'categoria': 'CAMPERA',
        'descripcion': 'Campera liviana con cierre frontal.',
        'precio_compra': '25000.00',
        'precio_venta': '48000.00',
        'variantes': [
            ('CAM-ROM-M-NEG', 'M', 'Negro'),
            ('CAM-ROM-L-VER', 'L', 'Verde'),
        ],
    },
    {
        'nombre': 'Jean recto clásico',
        'categoria': 'PANTALÓN',
        'descripcion': 'Jean de denim con corte recto.',
        'precio_compra': '28000.00',
        'precio_venta': '52000.00',
        'variantes': [
            ('JEA-REC-40-AZU', '40', 'Azul'),
            ('JEA-REC-42-AZU', '42', 'Azul'),
            ('JEA-REC-44-NEG', '44', 'Negro'),
        ],
    },
    {
        'nombre': 'Pantalón cargo de gabardina',
        'categoria': 'PANTALÓN',
        'descripcion': 'Pantalón cargo de gabardina con bolsillos laterales.',
        'precio_compra': '26000.00',
        'precio_venta': '49000.00',
        'variantes': [
            ('PAN-CAR-40-BEI', '40', 'Beige'),
            ('PAN-CAR-42-VER', '42', 'Verde'),
        ],
    },
    {
        'nombre': 'Short deportivo',
        'categoria': 'SHORT',
        'descripcion': 'Short liviano para uso deportivo.',
        'precio_compra': '12000.00',
        'precio_venta': '24000.00',
        'variantes': [
            ('SHO-DEP-S-NEG', 'S', 'Negro'),
            ('SHO-DEP-M-AZU', 'M', 'Azul'),
            ('SHO-DEP-L-GRI', 'L', 'Gris'),
        ],
    },
    {
        'nombre': 'Camisa de lino manga corta',
        'categoria': 'CAMISA',
        'descripcion': 'Camisa liviana de lino con manga corta.',
        'precio_compra': '22000.00',
        'precio_venta': '43000.00',
        'variantes': [
            ('CAM-LIN-M-NAT', 'M', 'Natural'),
            ('CAM-LIN-L-CEL', 'L', 'Celeste'),
        ],
    },
    {
        'nombre': 'Vestido midi básico',
        'categoria': 'VESTIDO',
        'descripcion': 'Vestido midi de diseño liso y corte recto.',
        'precio_compra': '24000.00',
        'precio_venta': '46000.00',
        'variantes': [
            ('VES-MID-S-NEG', 'S', 'Negro'),
            ('VES-MID-M-BOR', 'M', 'Bordó'),
        ],
    },
    {
        'nombre': 'Gorra clásica bordada',
        'categoria': 'ACCESORIOS',
        'descripcion': 'Gorra de gabardina con visera curva.',
        'precio_compra': '9000.00',
        'precio_venta': '19000.00',
        'variantes': [
            ('GOR-CLA-U-NEG', 'Único', 'Negro'),
            ('GOR-CLA-U-BEI', 'Único', 'Beige'),
        ],
    },
]


VARIANTE_EXISTENTE = ('REM-OVE-L-GRI', 'L', 'Gris')


class Command(BaseCommand):
    help = 'Carga un catálogo de demostración con productos, variantes y stock inicial.'

    @transaction.atomic
    def handle(self, *args, **options):
        productos_creados = 0
        variantes_creadas = 0
        movimientos_creados = 0

        categorias = sorted({item['categoria'] for item in CATALOGO} | {'REMERA'})
        objetos_categoria = {}
        for nombre in categorias:
            categoria, _ = Categoria.objects.get_or_create(
                nombre=nombre,
                defaults={'descripcion': f'Categoría de productos {nombre.lower()}.'},
            )
            objetos_categoria[nombre] = categoria

        for item in CATALOGO:
            producto, creado = Producto.objects.get_or_create(
                nombre=item['nombre'],
                defaults={
                    'categoria': objetos_categoria[item['categoria']],
                    'descripcion': item['descripcion'],
                    'precio_compra': Decimal(item['precio_compra']),
                    'precio_venta': Decimal(item['precio_venta']),
                    'activo': True,
                },
            )
            productos_creados += int(creado)
            if producto.categoria_id != objetos_categoria[item['categoria']].pk:
                raise CommandError(
                    f'El producto "{producto.nombre}" ya existe con otra categoría.'
                )

            for codigo, talle, color in item['variantes']:
                variante, creada = self._crear_variante(
                    producto, codigo, talle, color
                )
                variantes_creadas += int(creada)
                movimientos_creados += int(creada)

        producto_existente = Producto.objects.filter(nombre='REMERA OVERSIZE').first()
        if producto_existente:
            _, creada = self._crear_variante(
                producto_existente, *VARIANTE_EXISTENTE
            )
            variantes_creadas += int(creada)
            movimientos_creados += int(creada)

        self.stdout.write(self.style.SUCCESS(
            f'Catálogo listo: {productos_creados} productos nuevos, '
            f'{variantes_creadas} variantes nuevas y {movimientos_creados} '
            'movimientos de stock inicial.'
        ))

    def _crear_variante(self, producto, codigo, talle, color):
        existente = VarianteProducto.objects.filter(codigo=codigo).first()
        if existente:
            if existente.producto_id != producto.pk:
                raise CommandError(f'El código de variante "{codigo}" ya pertenece a otro producto.')
            return existente, False

        variante = VarianteProducto.objects.create(
            producto=producto,
            codigo=codigo,
            talle=talle,
            color=color,
            stock=STOCK_INICIAL,
        )
        MovimientoStock.objects.create(
            variante=variante,
            tipo=MovimientoStock.Tipo.ENTRADA,
            cantidad=STOCK_INICIAL,
            observacion=OBSERVACION_STOCK,
        )
        return variante, True
