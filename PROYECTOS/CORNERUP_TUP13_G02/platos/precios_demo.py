from .carta_demo import CARTA
from .models import OpcionPlato


# Importes de la carta de diciembre de 2026, en pesos argentinos.
PRECIOS = {
    'mayonesa-atun': 13_500,
    'mayonesa-ave': 12_500,
    'matambre-frio': 15_000,
    'salpicon-pollo': 12_500,
    'tomate-relleno': 10_500,
    'ensalada-rusa': 9_000,
    'jamon-crudo-frio': 16_000,
    'tabla-fiambres': 28_000,
    'lechuga-tomate': 8_000,
    'rucula': 8_500,
    'rucula-queso': 10_500,
    'chauchas': 8_500,
    'mixta': 8_500,
    'criolla': 8_500,
    'zanahoria': 7_500,
    'zanahoria-huevo': 8_500,
    'viejo-candil': 17_500,
    'mediterranea': 17_500,
    'giuliana': 16_500,
    'port-st-agustine': 15_000,
    'carolina': 15_500,
    'florencia': 16_000,
    'myconos': 13_500,
    'victoria': 15_500,
    'bora-bora': 16_500,
    'brujas': 18_500,
    'jamaica': 17_500,
    'azteca': 17_500,
    'milanesa': 19_000,
    'milanesa-napolitana': 23_500,
    'milanesa-pescado': 19_500,
    'milanesa-pollo-rellena': 23_000,
    'tortilla-papa': 15_000,
    'tortilla-acelga': 14_000,
    'omelette-jamon-queso': 12_500,
    'omelette-champinones': 13_000,
    'tarta-jamon-queso': 12_500,
    'tarta-verdura': 12_000,
    'tarta-gallega': 14_000,
    'pechuga-plancha': 17_500,
    'rabas': 26_000,
    'papas-baston': 9_000,
    'papas-espanolas': 9_500,
    'papas-noissette': 10_000,
    'papas-provenzal': 10_000,
    'pure-papa': 9_000,
    'pure-zapallo': 9_000,
    'arroz-blanco': 7_000,
    'acelga-salteada': 8_500,
    'huevos-fritos': 5_000,
    'tallarines': 11_000,
    'noquis': 11_500,
    'ravioles-verdura': 13_000,
    'sorrentinos-jamon-queso': 15_000,
    'canelones': 14_500,
    'fileto': 3_500,
    'bolognesa': 5_000,
    'salsa-blanca': 4_000,
    'salsa-rossini': 5_500,
    'salsa-4-quesos': 6_500,
    'crema-leche': 4_000,
    'crema-champinones': 5_500,
    'salsa-roquefort': 6_500,
    'salsa-viejo-candil': 6_000,
    'carne-estofado': 7_500,
    'pechuga-artesanal': 27_000,
    'lomo-artesanal': 34_000,
    'matambre-artesanal': 27_000,
    'candilito-pollo': 26_000,
    'candilito-carne': 31_000,
    'bife-chorizo': 31_000,
    'bife-costilla': 28_000,
    'medallones-lomo': 34_000,
    'pata-muslo-limon': 21_000,
    'sandwich-jamon-cocido': 8_500,
    'sandwich-queso': 8_000,
    'sandwich-mixto': 9_500,
    'sandwich-primavera': 10_500,
    'sandwich-jamon-crudo': 11_500,
    'sandwich-jamon-crudo-queso': 12_500,
    'sandwich-bondiola': 11_500,
    'sandwich-bondiola-queso': 12_500,
    'sandwich-matambre': 11_500,
    'sandwich-matambre-jamon-queso': 13_500,
    'sandwich-matambre-completo': 14_500,
    'pebete-jamon-queso': 9_500,
    'tostado-jamon-queso': 10_500,
    'medialunas-jamon-queso': 9_000,
    'hamburguesa': 14_000,
    'sandwich-lomo': 21_000,
    'sandwich-milanesa-pollo': 16_000,
    'sandwich-milanesa-ternera': 16_000,
    'sandwich-pechuga': 15_500,
    'ensalada-frutas': 6_500,
    'flan-casero': 6_500,
    'almendrado': 6_500,
    'durazno-al-natural': 5_500,
    'bombon-suizo': 7_000,
    'queso-dulce': 7_000,
    'helado-don-pedro': 8_500,
    'porcion-torta': 8_500,
    'panqueques': 8_500,
    'agua-eco-sin-gas-500': 4_000,
    'agua-eco-con-gas-500': 4_000,
    'coca-cola-original-354': 4_500,
    'coca-cola-sin-azucar-354': 4_500,
    'sprite-354': 4_500,
    'manaos-cola-600': 3_500,
    'levite-pomelo-500': 4_500,
    'limonada-400': 5_500,
    'soda-sifon-1000': 4_500,
    'quilmes-clasica-473': 6_000,
    'santa-julia-malbec-150': 5_500,
    'santa-julia-malbec-750': 16_500,
    'cafayate-torrontes-750': 15_000,
}

RECARGOS_SANDWICH = {'Con queso': 1_500, 'Con jamón y queso': 3_000, 'Completo': 5_500}
RECARGOS_VARIANTE = {
    'pechuga-artesanal': {'Champiñones': 2_000, 'Napolitana': 2_000, 'Roquefort': 2_000, 'Suiza': 2_000},
    'lomo-artesanal': {'Champiñón': 2_000},
    'matambre-artesanal': {'Roquefort': 1_000},
}
CON_GUARNICION_A_ELEGIR = {
    'milanesa', 'milanesa-napolitana', 'milanesa-pescado', 'milanesa-pollo-rellena', 'pechuga-plancha',
}
VERDURAS = (
    'lechuga', 'tomate', 'rúcula', 'chauchas', 'zanahoria', 'cebolla', 'repollo',
    'repollo colorado', 'ají', 'ajíes', 'apio', 'arvejas', 'choclo',
)
EXTRAS_ENSALADAS = (
    ('Huevo duro', 1_500), ('Choclo', 1_500), ('Aceitunas', 1_500), ('Queso (en cubos o rallado)', 2_500),
    ('Jamón cocido', 2_500), ('Champiñones', 3_000), ('Nueces', 3_000), ('Palmitos', 3_500),
    ('Atún', 4_500), ('Pollo', 5_000),
)
EXTRAS_CATEGORIA = {
    'ensaladas': EXTRAS_ENSALADAS,
    'ensaladas_especiales': EXTRAS_ENSALADAS,
    'platos_calientes': (
        ('Huevo frito', 2_500), ('A caballo (2 huevos fritos)', 4_500),
        ('Cheddar', 3_000), ('Cheddar y panceta', 5_500),
    ),
    'pastas': (('Queso rallado extra', 1_500),),
    'artesanales': (('Huevo frito', 2_500), ('Media porción extra de papas', 6_000)),
    'parrilla': (('Huevo frito', 2_500), ('A caballo (2 huevos fritos)', 4_500)),
    'sandwiches_frios': (('Lechuga y tomate', 1_000), ('Huevo', 1_500), ('Queso', 2_000),
                        ('Media porción de papas fritas', 6_000)),
    'sandwiches_calientes': (('Huevo frito', 2_500), ('Cheddar', 3_000), ('Panceta', 3_500)),
}
DULCE_DE_LECHE_Y_CREMA = (('Dulce de leche', 2_000), ('Crema', 2_000))
BOCHA_DE_HELADO = (('Bocha de helado', 3_500),)
EXTRAS_PLATO = {
    'tabla-fiambres': (('Porción extra de quesos', 7_000),),
    'hamburguesa': (('Medallón extra', 5_500),),
    'flan-casero': DULCE_DE_LECHE_Y_CREMA,
    'panqueques': DULCE_DE_LECHE_Y_CREMA + BOCHA_DE_HELADO,
    'ensalada-frutas': BOCHA_DE_HELADO,
    'porcion-torta': BOCHA_DE_HELADO,
}
EXTRAS_PAPAS = (('A la crema', 3_000), ('Cheddar', 3_500), ('Cheddar y panceta', 5_500), ('Huevo frito', 2_500))


def opciones_de(entrada, categoria):
    tipo = OpcionPlato.Tipo
    for nombre in entrada.ingredientes:
        yield tipo.INGREDIENTE, nombre, 0

    variante = RECARGOS_SANDWICH if entrada.acompanamiento == 'Papas rústicas' else RECARGOS_VARIANTE.get(entrada.codigo, {})
    for nombre in entrada.variantes:
        yield tipo.VARIANTE, nombre, variante.get(nombre, 0)

    if categoria == 'pastas':
        for salsa in CARTA['salsas']:
            yield tipo.SALSA, salsa.nombre, PRECIOS[salsa.codigo]
    if categoria == 'parrilla':
        for nombre in ('Champiñones', 'Roquefort', 'Provenzal'):
            yield tipo.SALSA, nombre, 6_000
    if categoria == 'parrilla' or entrada.codigo in CON_GUARNICION_A_ELEGIR:
        for guarnicion in CARTA['guarniciones']:
            yield tipo.GUARNICION, guarnicion.nombre, PRECIOS[guarnicion.codigo]
    if entrada.acompanamiento == 'Papas rústicas':
        yield tipo.GUARNICION, 'Papas rústicas con cheddar y panceta', 5_500
    if entrada.codigo in ('matambre-frio', 'jamon-crudo-frio', 'tomate-relleno'):
        yield tipo.GUARNICION, 'Ensalada rusa', 5_000

    if categoria in ('ensaladas', 'ensaladas_especiales'):
        presentes = {nombre.lower() for nombre in entrada.ingredientes}
        for origen in VERDURAS:
            if origen in presentes:
                for destino in VERDURAS:
                    if destino not in presentes:
                        yield tipo.CAMBIO_VERDURA, f'{origen} por {destino}', 0

    extras = EXTRAS_CATEGORIA.get(categoria, ()) + EXTRAS_PLATO.get(entrada.codigo, ())
    if categoria == 'guarniciones' and entrada.codigo.startswith('papas-'):
        extras += EXTRAS_PAPAS
        if entrada.codigo != 'papas-provenzal':
            extras += (('Provenzal', 1_000),)
    for nombre, recargo in extras:
        yield tipo.EXTRA, nombre, recargo
