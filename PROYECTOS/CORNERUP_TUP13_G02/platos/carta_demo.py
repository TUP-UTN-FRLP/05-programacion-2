from dataclasses import dataclass


@dataclass(frozen=True)
class Entrada:
    codigo: str
    nombre: str
    descripcion: str = ''
    ingredientes: tuple[str, ...] = ()
    variantes: tuple[str, ...] = ()
    habitual: str = ''
    acompanamiento: str = ''


def ensalada_especial(codigo, nombre, ingredientes, aderezo):
    componentes = tuple(ingredientes.split(', ')) + ('Aderezo',)
    descripcion = f'{ingredientes.capitalize()}. Aderezo de {aderezo}.'
    return Entrada(codigo, nombre, descripcion, ingredientes=componentes)


def sandwich_con_papas(codigo, nombre):
    return Entrada(
        codigo, nombre,
        variantes=('Sola', 'Con queso', 'Con jamón y queso', 'Completo'),
        habitual='Sola',
        acompanamiento='Papas rústicas',
    )


CARTA = {
    'platos_frios': (
        Entrada('mayonesa-atun', 'Mayonesa de atún'),
        Entrada('mayonesa-ave', 'Mayonesa de ave'),
        Entrada('matambre-frio', 'Matambre casero'),
        Entrada('salpicon-pollo', 'Salpicón de pollo'),
        Entrada('tomate-relleno', 'Tomate relleno (dos mitades)'),
        Entrada('ensalada-rusa', 'Ensalada rusa'),
        Entrada('jamon-crudo-frio', 'Jamón crudo'),
        Entrada('tabla-fiambres', 'Tabla de fiambres', 'Para dos personas.'),
    ),
    'ensaladas': (
        Entrada('lechuga-tomate', 'Lechuga y tomate', ingredientes=('Lechuga', 'Tomate')),
        Entrada('rucula', 'Rúcula', ingredientes=('Rúcula',)),
        Entrada('rucula-queso', 'Rúcula con queso', ingredientes=('Rúcula', 'Queso')),
        Entrada('chauchas', 'Chauchas', ingredientes=('Chauchas',)),
        Entrada('mixta', 'Mixta'),
        Entrada('criolla', 'Criolla'),
        Entrada('zanahoria', 'Zanahoria', ingredientes=('Zanahoria',)),
        Entrada('zanahoria-huevo', 'Zanahoria y huevo', ingredientes=('Zanahoria', 'Huevo')),
    ),
    'ensaladas_especiales': (
        ensalada_especial(
            'viejo-candil', 'Viejo candil',
            'pechuga de pollo, zanahoria, repollo, tomate, ajíes, arvejas, aceitunas negras',
            'aceite de oliva, jugo de limón, ajo y vino blanco',
        ),
        ensalada_especial(
            'mediterranea', 'Mediterránea',
            'atún, cebolla, ají, lechuga, apio, tomate, huevo duro',
            'vinagre, jugo de limón, mostaza y crema de leche',
        ),
        ensalada_especial(
            'giuliana', 'Giuliana',
            'queso gruyere, apio, cebolla, tomate, lechuga',
            'crema de leche, mostaza de Dijón y jugo de limón',
        ),
        ensalada_especial(
            'port-st-agustine', 'Port St. Agustine',
            'chauchas, tomate, arvejas, huevo duro, lechuga',
            'mayonesa y salsa inglesa',
        ),
        ensalada_especial(
            'carolina', 'Carolina',
            'champiñones, tomate, chauchas, zanahoria',
            'mayonesa, crema, mostaza y jugo de limón',
        ),
        ensalada_especial(
            'florencia', 'Florencia',
            'lechuga, zanahoria, cebolla, aceitunas negras, tomate, queso, huevo duro',
            'aceite de oliva, jugo de limón, vino blanco y ajo',
        ),
        ensalada_especial(
            'myconos', 'Myconos',
            'zanahoria, manzana verde, huevo duro',
            'mayonesa y crema de leche',
        ),
        ensalada_especial(
            'victoria', 'Victoria',
            'zanahoria, manzana verde, apio, arvejas, nueces picadas',
            'aceite de oliva, jugo de limón y pimienta negra',
        ),
        ensalada_especial(
            'bora-bora', 'Bora Bora',
            'palmitos, zanahoria, huevo duro, repollo colorado',
            'salsa golf y crema de leche',
        ),
        ensalada_especial(
            'brujas', 'Brujas',
            'pollo, jamón cocido, champiñones, huevo duro, zanahoria, apio, cebolla',
            'sal, pimienta y aceite',
        ),
        ensalada_especial(
            'jamaica', 'Jamaica',
            'pollo, lechuga, manzana verde, tomate, naranja',
            'sal, pimienta, aceite de oliva y mayonesa',
        ),
        ensalada_especial(
            'azteca', 'Azteca',
            'pollo, ají, manzana, choclo, cebolla',
            'sal, aceite, limón y jugo de pomelo',
        ),
    ),
    'platos_calientes': (
        Entrada('milanesa', 'Milanesa de ternera o pollo', variantes=('Ternera', 'Pollo')),
        Entrada('milanesa-napolitana', 'Milanesa napolitana de pollo o ternera', variantes=('Pollo', 'Ternera')),
        Entrada('milanesa-pescado', 'Milanesa de pescado'),
        Entrada('milanesa-pollo-rellena', 'Milanesa de pollo rellena de jamón y queso'),
        Entrada('tortilla-papa', 'Tortilla de papa'),
        Entrada('tortilla-acelga', 'Tortilla de acelga'),
        Entrada('omelette-jamon-queso', 'Omelette de jamón y queso'),
        Entrada('omelette-champinones', 'Omelette de champiñones'),
        Entrada('tarta-jamon-queso', 'Tarta de jamón y queso'),
        Entrada('tarta-verdura', 'Tarta de verdura'),
        Entrada('tarta-gallega', 'Tarta gallega', 'Porción, con atún.'),
        Entrada('pechuga-plancha', 'Pechuga de pollo a la plancha'),
        Entrada('rabas', 'Rabas'),
    ),
    'guarniciones': (
        Entrada('papas-baston', 'Papas fritas bastón'),
        Entrada('papas-espanolas', 'Papas fritas españolas'),
        Entrada('papas-noissette', 'Papas fritas noisette'),
        Entrada('papas-provenzal', 'Papas fritas bastón a la provenzal'),
        Entrada('pure-papa', 'Puré de papa'),
        Entrada('pure-zapallo', 'Puré de zapallo'),
        Entrada('arroz-blanco', 'Arroz blanco'),
        Entrada('acelga-salteada', 'Acelga salteada con ajo y cebolla', ingredientes=('Ajo', 'Cebolla')),
        Entrada('huevos-fritos', 'Huevos fritos (2)'),
    ),
    'pastas': (
        Entrada('ravioles-verdura', 'Ravioles de verdura'),
        Entrada('noquis', 'Ñoquis'),
        Entrada('tallarines', 'Tallarines'),
        Entrada('sorrentinos-jamon-queso', 'Sorrentinos de jamón y queso'),
        Entrada('canelones', 'Canelones de verdura o jamón y queso', variantes=('Verdura', 'Jamón y queso')),
    ),
    'salsas': (
        Entrada('fileto', 'Fileto'),
        Entrada('bolognesa', 'Bolognesa'),
        Entrada('salsa-blanca', 'Salsa blanca'),
        Entrada('salsa-rossini', 'Salsa Rossini'),
        Entrada('salsa-4-quesos', 'Salsa 4 quesos'),
        Entrada('crema-leche', 'Crema de leche'),
        Entrada('crema-champinones', 'Crema de champiñones'),
        Entrada('salsa-roquefort', 'Salsa de roquefort'),
        Entrada('salsa-viejo-candil', 'Salsa Viejo Candil', 'Crema, vino blanco, fileto y champiñones.'),
        Entrada('carne-estofado', 'Carne de estofado'),
    ),
    'artesanales': (
        Entrada(
            'pechuga-artesanal', 'Pechuga de pollo artesanal',
            variantes=('Manteca negra', 'Azafrán', 'Ajillo', 'Champiñones', 'Napolitana', 'Roquefort', 'Suiza'),
            acompanamiento='Papas noisette',
        ),
        Entrada(
            'lomo-artesanal', 'Lomo artesanal',
            variantes=('Ajillo', 'Provenzal', 'Manteca negra', 'Champiñón'),
            acompanamiento='Papas noisette',
        ),
        Entrada(
            'matambre-artesanal', 'Matambre casero artesanal',
            variantes=('Roquefort', 'Crema de leche'),
            acompanamiento='Papas noisette',
        ),
        Entrada(
            'candilito-pollo', 'Candilito de pollo',
            'Pollo, cebolla, tomate, champiñones y bacon.',
            ingredientes=('Cebolla', 'Tomate', 'Champiñones', 'Bacon'),
            acompanamiento='Papas fritas',
        ),
        Entrada(
            'candilito-carne', 'Candilito de carne',
            'Lomo, cebolla, tomate, champiñones y bacon.',
            ingredientes=('Cebolla', 'Tomate', 'Champiñones', 'Bacon'),
            acompanamiento='Papas fritas',
        ),
    ),
    'parrilla': (
        Entrada('bife-chorizo', 'Bife de chorizo'),
        Entrada('bife-costilla', 'Bife de costilla'),
        Entrada('medallones-lomo', 'Medallones de lomo'),
        Entrada('pata-muslo-limon', 'Pata y muslo al limón (al horno)'),
    ),
    'sandwiches_frios': (
        Entrada('sandwich-jamon-cocido', 'Jamón cocido'),
        Entrada('sandwich-queso', 'Queso'),
        Entrada('sandwich-mixto', 'Mixto'),
        Entrada('sandwich-primavera', 'Primavera'),
        Entrada('sandwich-jamon-crudo', 'Jamón crudo (sándwich frío)'),
        Entrada('sandwich-jamon-crudo-queso', 'Jamón crudo con queso'),
        Entrada('sandwich-bondiola', 'Bondiola'),
        Entrada('sandwich-bondiola-queso', 'Bondiola con queso'),
        Entrada('sandwich-matambre', 'Matambre casero (sándwich frío)'),
        Entrada('sandwich-matambre-jamon-queso', 'Matambre casero con jamón y queso'),
        Entrada('sandwich-matambre-completo', 'Matambre casero completo'),
    ),
    'sandwiches_calientes': (
        Entrada('pebete-jamon-queso', 'Pebete de jamón y queso'),
        Entrada('tostado-jamon-queso', 'Tostado de jamón y queso'),
        Entrada('medialunas-jamon-queso', 'Medialunas con jamón y queso', 'Dos unidades.'),
        sandwich_con_papas('hamburguesa', 'Hamburguesa'),
        sandwich_con_papas('sandwich-lomo', 'Lomo'),
        sandwich_con_papas('sandwich-milanesa-pollo', 'Milanesa de pollo (sándwich caliente)'),
        sandwich_con_papas('sandwich-milanesa-ternera', 'Milanesa de ternera (sándwich caliente)'),
        sandwich_con_papas('sandwich-pechuga', 'Pechuga de pollo'),
    ),
    'postres': (
        Entrada('ensalada-frutas', 'Ensalada de frutas'),
        Entrada('flan-casero', 'Flan casero'),
        Entrada('almendrado', 'Almendrado'),
        Entrada('durazno-al-natural', 'Durazno al natural'),
        Entrada('bombon-suizo', 'Bombón Suizo'),
        Entrada('queso-dulce', 'Queso y dulce'),
        Entrada('helado-don-pedro', 'Helado Don Pedro'),
        Entrada('porcion-torta', 'Porción de torta', 'Consultar por las variedades disponibles.'),
        Entrada('panqueques', 'Panqueques'),
    ),
    'bebidas': (
        Entrada('agua-eco-sin-gas-500', 'Agua Eco de los Andes sin gas (botella de 500 ml)'),
        Entrada('agua-eco-con-gas-500', 'Agua Eco de los Andes con gas (botella de 500 ml)'),
        Entrada('coca-cola-original-354', 'Coca-Cola Original (lata de 354 ml)'),
        Entrada('coca-cola-sin-azucar-354', 'Coca-Cola Sin Azúcar (lata de 354 ml)'),
        Entrada('sprite-354', 'Sprite (lata de 354 ml)'),
        Entrada('manaos-cola-600', 'Manaos Cola (botella de 600 ml)'),
        Entrada('levite-pomelo-500', 'Levité Pomelo (botella de 500 ml)'),
        Entrada('limonada-400', 'Limonada de la casa (vaso de 400 ml)'),
        Entrada('soda-sifon-1000', 'Soda (sifón de 1 litro)'),
        Entrada('quilmes-clasica-473', 'Cerveza rubia Quilmes Clásica (lata de 473 ml)'),
        Entrada('santa-julia-malbec-150', 'Vino tinto Santa Julia Malbec (copa de 150 ml)'),
        Entrada('santa-julia-malbec-750', 'Vino tinto Santa Julia Malbec (botella de 750 ml)'),
        Entrada('cafayate-torrontes-750', 'Vino blanco Cafayate Torrontés (botella de 750 ml)'),
    ),
}
