# Guía de estilos — Gestión de Tienda

Esta guía define el lenguaje visual común del sistema para que las pantallas de productos, inventario, ventas, usuarios y dashboard se vean como una sola aplicación. Está basada en el boceto visual compartido por el equipo.

## 1. Dirección visual

Interfaz de gestión para uso interno: clara, cálida y práctica. Priorizar lectura rápida, formularios directos y tablas fáciles de recorrer. Usar el color terracota para las acciones principales y el azul petróleo para la navegación y los elementos estructurales.

## 2. Paleta de colores

| Token | Color | Uso |
|---|---|---|
| `--color-primary` | `#243B53` | Barra lateral, títulos fuertes, botones secundarios y texto destacado |
| `--color-accent` | `#C46A4A` | Acción principal, enlaces destacados e indicadores de selección |
| `--color-bg` | `#F2F4F7` | Fondo general de la aplicación |
| `--color-surface` | `#FFFFFF` | Tarjetas, formularios, tablas y menús desplegables |
| `--color-sidebar` | `#DBE7EF` | Fondo de la navegación lateral |
| `--color-text` | `#243B53` | Texto principal |
| `--color-muted` | `#718096` | Ayudas, subtítulos, fechas y metadatos |
| `--color-border` | `#E6EAF0` | Bordes y divisores |
| `--color-success` | `#26734D` | Confirmaciones y stock suficiente |
| `--color-success-bg` | `#E8F4EC` | Fondo de etiquetas de estado correcto |
| `--color-warning` | `#A35C14` | Stock bajo y advertencias |
| `--color-warning-bg` | `#FFF3DF` | Fondo de etiquetas de advertencia |
| `--color-danger` | `#B42318` | Errores, acciones destructivas y stock agotado |
| `--color-danger-bg` | `#FDECEC` | Fondo de alertas de error |

### Reglas de color

- Usar `--color-accent` para una acción primaria por pantalla. No resaltar todos los botones.
- Usar `--color-primary` en la navegación y en elementos que deban sentirse estables.
- No comunicar estados solamente con color: acompañarlos con texto o un icono accesible, por ejemplo “Stock bajo”.
- Mantener los fondos claros y reservar los colores saturados para acciones y estados.

## 3. Tipografía

Usar una fuente sans serif del sistema, sin descargar dependencias externas:

```css
font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
```

| Uso | Tamaño recomendado | Peso |
|---|---:|---:|
| Título de página | 24–28 px | 700 |
| Título de sección o tarjeta | 16–18 px | 600–700 |
| Texto normal y controles | 14–16 px | 400 |
| Etiquetas de tabla y metadatos | 11–13 px | 500–600 |
| Ayuda o texto secundario | 12–14 px | 400 |

Usar títulos descriptivos y breves: “Historial de ventas”, “Registrar venta”, “Productos”. Evitar párrafos largos en pantallas operativas.

## 4. Estructura y espaciado

- Fondo de página: `--color-bg`.
- Navegación lateral en escritorio: aproximadamente 220–250 px de ancho, con nombre del sistema arriba y usuario abajo.
- Contenido: ancho flexible con un máximo aproximado de 1440 px y padding de 24–32 px.
- Tarjetas: superficie blanca, borde `1px solid var(--color-border)`, radio de 10–12 px y padding de 16–24 px.
- Usar una escala de separación consistente: 4, 8, 12, 16, 24 y 32 px.
- Mantener alineadas las etiquetas, campos, botones y encabezados de tabla.
- En escritorio, usar dos columnas para paneles complementarios; en móvil, apilarlas.

## 5. Navegación

La navegación compartida debe aparecer en todas las secciones:

1. Resumen
2. Productos
3. Inventario
4. Ventas

La sección activa se marca con una superficie blanca o un indicador de acento, texto `--color-primary` y peso semibold. Los iconos son opcionales; si se usan, mantener una sola familia de iconos y el mismo tamaño en toda la aplicación. No mezclar emojis con iconos de interfaz.

En pantallas angostas, reemplazar la barra lateral por un menú compacto que no tape el contenido.

## 6. Componentes

### Botones

- **Primario:** fondo `--color-accent`, texto blanco. Para la acción principal: “Guardar producto”, “Confirmar venta”.
- **Secundario:** fondo blanco, borde `--color-border`, texto `--color-primary`. Para “Cancelar” o acciones alternativas.
- **Enlace:** texto `--color-accent`, sin apariencia de botón cuando sea navegación secundaria.
- Altura mínima recomendada: 40 px; radio: 6–8 px; padding horizontal: 14–18 px.
- Mostrar estados hover y focus. Deshabilitar visualmente el botón mientras se guarda o cuando la acción no esté disponible.
- No colocar dos botones primarios con el mismo peso visual en la misma sección.

### Formularios

- Mostrar siempre la etiqueta encima del campo; no usar el placeholder como única etiqueta.
- Campos con fondo blanco, borde `--color-border`, radio de 6 px y altura mínima de 40 px.
- Las ayudas van debajo del campo en `--color-muted`.
- Los errores se muestran junto al campo afectado, en `--color-danger`, con una explicación concreta.
- Agrupar campos relacionados en secciones cortas.
- En el formulario de venta, al elegir una variante mostrar talle, color y stock disponible. Marcar el error en la fila cuyo pedido supere el stock.

### Tablas

- Usar encabezado con fondo `#F4F6F8`, texto secundario en mayúsculas pequeñas y filas blancas.
- Separar filas con un borde inferior; evitar bordes verticales salvo que hagan falta para leer datos densos.
- Alinear cantidades y totales a la derecha; alinear nombres y estados a la izquierda.
- Mantener visibles las acciones principales de cada fila, por ejemplo “Ver detalle”.
- En móvil, permitir desplazamiento horizontal o convertir cada fila en una tarjeta; no comprimir los datos hasta volverlos ilegibles.

### Tarjetas e indicadores

- Las tarjetas de resumen muestran una etiqueta breve, un valor destacado y, si hace falta, una aclaración.
- Mantener el mismo alto, padding y jerarquía visual entre indicadores del dashboard.
- Usar verde para resultados correctos, ámbar para atención y rojo para error o agotado.

### Etiquetas de estado

Usar chips de fondo suave con texto legible: “Activo”, “Stock bajo”, “Agotado”. El chip debe ajustarse al texto, tener radio tipo píldora y no ser la única forma de comunicar el estado.

### Mensajes

- Confirmación: verde suave y texto como “Venta #104 registrada correctamente”.
- Advertencia: ámbar, explicar qué requiere atención.
- Error: rojo, indicar cómo corregirlo.
- Colocar el mensaje cerca del encabezado o del campo relacionado; no depender de alertas que desaparecen enseguida.

## 7. Criterios por pantalla

### Dashboard

- Mostrar primero indicadores de ventas y stock que ayuden a decidir qué hacer.
- Debajo, mostrar ventas recientes y variantes con stock bajo en dos paneles.
- Las tarjetas deben enlazar a la sección correspondiente cuando sea útil.

### Productos e inventario

- Poner búsqueda y filtros antes de la tabla.
- En la lista de productos mostrar nombre, categoría, precio, cantidad de variantes y estado.
- Mostrar el stock por variante concreta (producto, talle y color), no solamente un total por producto.
- Señalar stock bajo con texto y etiqueta ámbar; agotado con etiqueta roja.

### Registro de venta

- Mantener visibles las filas de productos, cantidades, subtotales, medio de pago y total.
- Permitir agregar y quitar filas sin perder los datos ya cargados.
- Presentar el total con jerarquía visual fuerte antes de confirmar.
- Usar “Confirmar venta” como acción primaria y pedir confirmación solo si el flujo del equipo lo requiere.

### Historial de ventas

- Ubicar filtros de fecha y medio de pago arriba de la tabla.
- Mostrar número, fecha, medio de pago, usuario y total.
- Permitir abrir el detalle de cada operación.
- Mantener un estado vacío útil, por ejemplo “No hay ventas para las fechas seleccionadas”, con una forma clara de limpiar los filtros.

## 8. Accesibilidad y adaptación

- Mantener contraste suficiente entre texto y fondo; no usar texto gris claro para información esencial.
- Todos los campos deben tener etiqueta asociada y todos los controles deben poder usarse con teclado.
- El foco de teclado debe ser visible. No eliminar el `outline` sin reemplazarlo.
- Usar botones para acciones y enlaces para navegación.
- Respetar `lang="es"`, textos en español y formatos locales de fecha y moneda.
- A 320 px de ancho, el contenido debe seguir siendo utilizable sin superposición de controles.
- No depender de animaciones para transmitir información; respetar `prefers-reduced-motion` si se agregan transiciones.

## 9. Variables CSS sugeridas

Definir los tokens una sola vez en la hoja de estilos compartida:

```css
:root {
  --color-primary: #243B53;
  --color-accent: #C46A4A;
  --color-bg: #F2F4F7;
  --color-surface: #FFFFFF;
  --color-sidebar: #DBE7EF;
  --color-text: #243B53;
  --color-muted: #718096;
  --color-border: #E6EAF0;
  --color-success: #26734D;
  --color-success-bg: #E8F4EC;
  --color-warning: #A35C14;
  --color-warning-bg: #FFF3DF;
  --color-danger: #B42318;
  --color-danger-bg: #FDECEC;

  --radius-card: 12px;
  --radius-control: 7px;
  --shadow-card: 0 1px 3px rgb(36 59 83 / 8%);
  --content-max-width: 1440px;
}
```

## 10. Organización recomendada en Django

- Crear una plantilla compartida `templates/base.html` con navegación, encabezado y bloques de contenido.
- Guardar la hoja compartida en `static/css/styles.css` y cargarla desde `base.html` con `{% load static %}`.
- Hacer que las plantillas de cada app extiendan la base con `{% extends 'base.html' %}`.
- Mantener las reglas compartidas en una sola hoja. Agregar CSS propio de una pantalla solo cuando no se pueda resolver con los componentes comunes.
- Usar nombres de clase descriptivos y consistentes, por ejemplo `.page-header`, `.card`, `.button--primary`, `.table`, `.badge--warning` y `.form-field`.

## 11. Lista rápida antes de integrar una pantalla

- ¿Extiende la plantilla compartida y usa la navegación común?
- ¿Respeta paleta, tipografía, radios y espaciado de esta guía?
- ¿Las etiquetas de campos son visibles y los errores se entienden?
- ¿Los estados de stock y operación usan texto además del color?
- ¿La pantalla sigue siendo legible en móvil y con teclado?
- ¿Hay un estado vacío cuando la lista no tiene resultados?
