"""
PDF de una expensa, con ReportLab (solo Python: no hace falta instalar nada más
en Windows). Se genera en memoria (BytesIO), sin guardar archivos.

Los datos salen de servicios.detalle_de_expensa(), igual que en la pantalla:
acá no se calcula nada, solo se da formato.

Seguridad:
- Paragraph de ReportLab interpreta etiquetas (<b>, <font>...): TODO texto que
  viene de la base se escapa con `texto()` antes de pasarlo.
- No se incluyen datos personales (titular, DNI, email, teléfono) ni datos de
  otras unidades: solo la unidad de la expensa.
"""
from io import BytesIO
from xml.sax.saxutils import escape

from django.http import HttpResponse
from django.utils.text import slugify
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import servicios

ANCHO_UTIL = A4[0] - 4 * cm                      # márgenes de 2 cm
ANCHOS_COLUMNAS = [ANCHO_UTIL - 7 * cm, 3.5 * cm, 3.5 * cm]
COLOR_MARCA = colors.HexColor('#0f4c5c')          # el mismo de la paleta del sitio
# Estado: el color ayuda, pero la palabra (Pagada / Impaga) va siempre escrita.
COLOR_PAGADA = '#1b5e20'                          # verde oscuro
COLOR_IMPAGA = '#8b1a1a'                          # rojo oscuro

_estilos = getSampleStyleSheet()
TITULO = ParagraphStyle('Titulo', parent=_estilos['Title'], textColor=COLOR_MARCA, spaceAfter=4)
SUBTITULO = ParagraphStyle('Subtitulo', parent=_estilos['Heading2'], spaceBefore=0)
NORMAL = ParagraphStyle('Normal', parent=_estilos['Normal'], fontSize=10, leading=13)
CELDA = ParagraphStyle('Celda', parent=NORMAL, splitLongWords=1)   # parte palabras que no entran
CELDA_MONTO = ParagraphStyle('CeldaMonto', parent=CELDA, alignment=TA_RIGHT)
ENCABEZADO = ParagraphStyle('Encabezado', parent=CELDA, fontName='Helvetica-Bold', textColor=colors.white)
ENCABEZADO_MONTO = ParagraphStyle('EncabezadoMonto', parent=ENCABEZADO, alignment=TA_RIGHT)
TOTAL = ParagraphStyle('Total', parent=CELDA, fontName='Helvetica-Bold')
TOTAL_MONTO = ParagraphStyle('TotalMonto', parent=TOTAL, alignment=TA_RIGHT)


# ---------------------------------------------------------------------------
# Formato (argentino, a mano: no depende de USE_THOUSAND_SEPARATOR ni del idioma)
# ---------------------------------------------------------------------------

def numero(valor):
    """Decimal('1234.5') -> '1.234,50'."""
    con_comas = f'{valor:,.2f}'                  # '1,234.50' (formato de Python)
    return con_comas.replace(',', '_').replace('.', ',').replace('_', '.')


def pesos(valor):
    return f'$ {numero(valor)}'


def texto(valor, estilo=NORMAL):
    """Paragraph con el texto ESCAPADO: '<b>' se ve como '<b>', no pone negrita."""
    return Paragraph(escape(str(valor)), estilo)


def dato(etiqueta, valor):
    """'Período: 01/2027' (la etiqueta es nuestra; el valor se escapa)."""
    return Paragraph(f'<b>{etiqueta}:</b> {escape(str(valor))}', NORMAL)


def dato_estado(expensa):
    """'Estado: Impaga' con la palabra en rojo oscuro, o 'Pagada' en verde oscuro."""
    color = COLOR_PAGADA if expensa.pagada else COLOR_IMPAGA
    return Paragraph(
        f'<b>Estado:</b> <font color="{color}"><b>{escape(expensa.estado)}</b></font>', NORMAL
    )


# ---------------------------------------------------------------------------
# Contenido
# ---------------------------------------------------------------------------

def tabla_de_gastos(expensa, detalle):
    filas = [[
        texto('Concepto', ENCABEZADO),
        texto('Total del edificio', ENCABEZADO_MONTO),
        texto('Paga la unidad', ENCABEZADO_MONTO),
    ]]
    for item in detalle.items:
        filas.append([
            texto(item.concepto, CELDA),
            texto(pesos(item.monto_gasto), CELDA_MONTO),
            texto(pesos(item.monto), CELDA_MONTO),
        ])
    filas.append([
        texto('Total', TOTAL),
        texto(pesos(detalle.total_edificio), TOTAL_MONTO),
        texto(pesos(expensa.monto), TOTAL_MONTO),
    ])
    # repeatRows=1: si la tabla sigue en otra hoja, el encabezado se repite.
    tabla = Table(filas, colWidths=ANCHOS_COLUMNAS, repeatRows=1)
    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), COLOR_MARCA),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LINEBELOW', (0, 0), (-1, -2), 0.25, colors.lightgrey),
        ('LINEABOVE', (0, -1), (-1, -1), 1, COLOR_MARCA),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#eef4f5')),
    ]))
    return tabla


def armar_contenido(expensa, detalle):
    """La lista de bloques (flowables) del PDF. Separada para poder testearla."""
    contenido = [
        texto('Consorcio Sur', TITULO),
        texto('Liquidación de expensas', SUBTITULO),
        dato('Período', expensa.periodo),          # '01/2027' (armado sin separador de miles)
        dato('Unidad', expensa.unidad),
        dato_estado(expensa),
    ]
    if expensa.pagada and expensa.fecha_pago:
        contenido.append(dato('Fecha de pago', expensa.fecha_pago.strftime('%d/%m/%Y')))
    if detalle.items:
        contenido.append(dato('Porcentaje aplicado', f'{numero(detalle.porcentaje)}%'))
    contenido.append(Spacer(1, 0.4 * cm))

    if detalle.items:
        contenido.append(tabla_de_gastos(expensa, detalle))
    else:
        contenido.append(texto('Esta expensa no tiene detalle de gastos.'))
        contenido.append(Spacer(1, 0.2 * cm))
        contenido.append(dato('Total', pesos(expensa.monto)))
    return contenido


def pdf_de_expensa(expensa, detalle, comprimir=True):
    """Los bytes del PDF. comprimir=False solo para los tests (para poder leer el texto)."""
    salida = BytesIO()
    documento = SimpleDocTemplate(
        salida, pagesize=A4,
        leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
        title=f'Expensa {expensa.periodo}', author='Consorcio Sur',
        pageCompression=1 if comprimir else 0,
    )

    def pie(canvas, doc):
        # drawString escribe texto plano (no interpreta etiquetas).
        canvas.saveState()
        canvas.setFont('Helvetica', 8)
        canvas.setFillColor(colors.grey)
        canvas.drawString(2 * cm, 1.2 * cm, f'Consorcio Sur · Expensa {expensa.periodo}')
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f'Página {doc.page}')
        canvas.restoreState()

    documento.build(armar_contenido(expensa, detalle), onFirstPage=pie, onLaterPages=pie)
    return salida.getvalue()


def nombre_de_archivo(expensa):
    """Lo arma el servidor: 'expensa-2027-01-1-a.pdf' (slugify deja solo a-z, 0-9 y '-')."""
    return f'expensa-{expensa.anio}-{expensa.mes:02d}-{slugify(str(expensa.unidad))}.pdf'


def respuesta_pdf(expensa):
    """
    La respuesta HTTP con el PDF descargable. Quien llama ya comprobó el permiso
    y buscó la expensa dentro de lo que el usuario puede ver.
    """
    contenido = pdf_de_expensa(expensa, servicios.detalle_de_expensa(expensa))
    respuesta = HttpResponse(contenido, content_type='application/pdf')
    respuesta['Content-Disposition'] = f'attachment; filename="{nombre_de_archivo(expensa)}"'
    # Datos de un vecino: que no los guarde ningún caché (ni el del navegador).
    respuesta['Cache-Control'] = 'private, no-store'
    return respuesta
