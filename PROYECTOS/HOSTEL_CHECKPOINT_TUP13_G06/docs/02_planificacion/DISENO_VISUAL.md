# Diseño visual — CHECKPOINT

Responsable: **Lucio**. Estilo claro de montaña (D-76), que reemplaza al azul noche. Todo está en `static/css/checkpoint.css`.

## Idea
Tiene que poder usarlo cualquier persona, con una mano y en el celular. Letra grande, pocos colores con un significado fijo y una acción principal por pantalla.

## Colores
### Página del visitante (clara)
| Color | Valor | Para qué |
|---|---|---|
| Fondo y tarjetas | `#F6F8F7`, `#FFFFFF` | La página |
| Texto y texto suave | `#14262B`, `#4C6067` | Leer |
| Lago | `#1F5D70` | Enlaces y botones de apoyo |
| Amarillo | `#FFC857` con letra oscura | **La acción principal**: reservar, cobrar, guardar |
| Madera | `#5B3A24` | Los números de habitación y las fechas |
| Bien, mal, aviso | `#1D6A45`, `#A32A20`, `#7A5200` | Estados, siempre con su palabra |

### Pantallas del personal (modo oscuro, D-115)
Mismo diseño, otros colores: azul, blanco y gris.

| Color | Valor | Para qué |
|---|---|---|
| Fondo y tarjetas | `#0B1626`, `#12233A` | La pantalla |
| Menú | `#16294A` | El menú lateral |
| Texto y texto suave | `#E8EEF6`, `#A8B9CF` | Leer |
| Azul | `#2F6FDB` con letra blanca | **La acción principal** |
| Celeste | `#7DB5F2` | Enlaces y lo que está elegido |
| Bien, mal, aviso | `#7FDDA6`, `#FF9E96`, `#F6C560` | Estados, siempre con su palabra |

Las hojas para imprimir son siempre blancas con letra oscura.

## Letras
National Park para títulos y números; Schibsted Grotesk para el texto. Las dos son de Google Fonts, con las del sistema como respaldo.

## Reglas
1. Cada estado lleva color **y** palabra: nadie depende del color.
2. La plata va con `$` y puntos de miles, y lo importante, grande.
3. Botones de 44 px de alto o más.
4. Los mensajes de error dicen qué hacer.
5. Nada se corre de costado a 390 px. Las tablas se vuelven fichas en el celular.
6. Sin palabras técnicas: "Esperando el pago", no "pendiente de acreditación".
7. Sin JavaScript propio: menús con Bootstrap y gráficos con HTML y CSS.

## Piezas
- **Visitante:** barra de arriba con WhatsApp siempre a mano, portada con buscador y tarjetas de habitación con foto.
- **Personal:** menú lateral fijo en la computadora y desplegable en el celular, con "Nueva reserva" siempre visible. Las pantallas que van juntas comparten pestañas (`_solapas.html`).
- **Hoy:** una tarjeta por habitación. Verde, disponible; azul, ocupada; amarillo, en limpieza; gris, no disponible.
- **Marca:** isotipo con un pin y una tilde, logo y favicon en SVG (`static/img/`).

## Accesibilidad
Foco visible, enlace para saltar al contenido, títulos en orden, textos para lectores de pantalla y sin movimiento si el sistema lo pide. Las fotos tienen descripción y sus créditos están en `static/img/fotos/CREDITOS.md`.
