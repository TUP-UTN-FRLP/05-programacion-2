"""Las temáticas de la portada (D-119): qué foto, qué saludo y qué textos trae cada una.

Para sumar otra alcanza con agregarla acá, con una foto de static/img/fotos/lugar/. La decoración es CSS
(clase cp-decorado--<clave>). Los textos se pueden cambiar desde "Mi página"; si se dejan vacíos, van estos.
"""

SIEMPRE = "siempre"

TEMATICAS = {
    SIEMPRE: {
        "nombre": "La de siempre", "foto": "portada", "icono": "bi-house-heart", "saludo": "",
        "titulo": "", "texto": "", "alt": "Lago y montañas de la zona de Bariloche",
    },
    "verano": {
        "nombre": "Verano", "foto": "verano", "icono": "bi-sun", "saludo": "Verano en Bariloche",
        "titulo": "El verano empieza en el lago",
        "texto": "Playa, muelle y senderos a pocos minutos. A la vuelta, una ducha, buena charla y una cama cómoda.",
        "alt": "Muelle sobre un lago azul, con montañas al fondo",
    },
    "otonio": {
        "nombre": "Otoño", "foto": "trekking", "icono": "bi-tree", "saludo": "Otoño en Bariloche",
        "titulo": "Otoño para caminar la montaña",
        "texto": "Menos gente, senderos de colores y el hogar prendido cuando volvés.",
        "alt": "Dos personas caminando por un sendero de montaña",
    },
    "invierno": {
        "nombre": "Invierno", "foto": "nieve", "icono": "bi-snow", "saludo": "Temporada de nieve",
        "titulo": "Nieve afuera, abrigo adentro",
        "texto": "Guardaesquíes, calefacción central y chocolate caliente para cerrar el día.",
        "alt": "Casa iluminada en un bosque nevado, de noche",
    },
    "navidad": {
        "nombre": "Navidad", "foto": "noche", "icono": "bi-gift", "saludo": "¡Feliz Navidad!",
        "titulo": "Pasá la Navidad con nosotros",
        "texto": "Mesa larga, luces y brindis con gente de todos lados. Vení solo, en pareja o con la familia.",
        "alt": "Cabaña con luces encendidas, de noche",
    },
    "anio_nuevo": {
        "nombre": "Año Nuevo", "foto": "fogon", "icono": "bi-stars", "saludo": "¡Feliz Año Nuevo!",
        "titulo": "Empezá el año en Bariloche",
        "texto": "Fogón, música y el primer brindis del año bajo las estrellas.",
        "alt": "Un grupo alrededor de un fogón, de noche",
    },
    "patrias": {
        "nombre": "Fechas patrias", "foto": "mate", "icono": "bi-flag", "saludo": "¡Viva la Patria!",
        "titulo": "Fin de semana largo con mate y locro",
        "texto": "Aprovechá el feriado: descanso, comida casera y montaña.",
        "alt": "Un mate servido",
    },
}

OPCIONES = [(clave, tema["nombre"]) for clave, tema in TEMATICAS.items()]
