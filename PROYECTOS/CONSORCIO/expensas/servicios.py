from dataclasses import dataclass, field
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Exists, OuterRef, Q, Sum
from django.utils import timezone

from consorcio.permisos import puede_pagar_en_el_portal
from unidades.models import Unidad

from .models import MESES, CuponPago, Expensa, Gasto, ItemExpensa, generar_codigo_cupon

CENTAVO = Decimal('0.01')


MENSAJE_PAGADA = 'No se puede modificar una expensa pagada.'
MENSAJE_CON_DETALLE = (
    'Esta expensa se generó con detalle de gastos: no se puede cambiar su unidad, '
    'período ni monto. Si está impaga, eliminala y volvé a generarla.'
)
# Los datos que el detalle de gastos "congela" (el resto, como el pago, sí cambia).
CAMPOS_FIJOS_CON_DETALLE = {'unidad', 'mes', 'anio', 'monto'}


def validar_periodo_libre(unidad, mes, anio, excluir_pk=None):
    """
    Regla: una unidad no puede tener dos expensas del mismo período.
    excluir_pk: al editar, la propia expensa no cuenta como duplicado.
    """
    expensas = Expensa.objects.filter(unidad=unidad, mes=mes, anio=anio)
    if excluir_pk is not None:
        expensas = expensas.exclude(pk=excluir_pk)
    if expensas.exists():
        raise ValidationError(
            f'La unidad {unidad} ya tiene una expensa para {mes:02d}/{anio}.'
        )


def validar_modificable(expensa):
    """Regla: una expensa pagada no se edita ni se elimina (el pago es definitivo)."""
    if expensa.pagada:
        raise ValidationError(MENSAJE_PAGADA)


@transaction.atomic
def eliminar_expensa(expensa):
    """
    Una expensa impaga solo puede tener cupones pendientes o anulados (nunca uno
    pagado): se borran antes, porque CuponPago.expensa es PROTECT.
    """
    validar_modificable(expensa)
    expensa.cupones.all().delete()
    expensa.delete()


def tiene_detalle(expensa):
    return expensa.pk is not None and expensa.items.exists()


def validar_sin_detalle(expensa):
    """Regla: una expensa con detalle no cambia unidad, período ni monto."""
    if tiene_detalle(expensa):
        raise ValidationError(MENSAJE_CON_DETALLE)


def validar_cambios_expensa(expensa, campos_cambiados):
    """
    Para el admin de Django, que deja editar todos los campos:
    - una expensa PAGADA no cambia nada (ni vuelve a impaga);
    - una con detalle no cambia unidad, período ni monto;
    - una impaga sí se puede marcar como pagada.
    Se mira el estado guardado en la base (no lo que viene en el formulario).
    """
    if expensa.pk is None or not campos_cambiados:
        return
    guardada = Expensa.objects.get(pk=expensa.pk)
    if guardada.pagada:
        raise ValidationError(MENSAJE_PAGADA)
    if CAMPOS_FIJOS_CON_DETALLE & set(campos_cambiados):
        validar_sin_detalle(guardada)


@transaction.atomic
def actualizar_expensa(expensa):
    """
    Guarda los cambios de una expensa impaga. Sus cupones pendientes se anulan:
    llevan copiado el monto y el período viejos.
    """
    validar_modificable(expensa)
    validar_sin_detalle(expensa)
    expensa.save()
    anular_cupones_pendientes(expensa)
    return expensa


def crear_expensa(unidad, mes, anio, monto):
    validar_periodo_libre(unidad, mes, anio)
    expensa = Expensa(unidad=unidad, mes=mes, anio=anio, monto=monto)
    expensa.full_clean()
    expensa.save()
    return expensa


@transaction.atomic
def registrar_pago(expensa):
    """
    Regla: una expensa no se puede pagar dos veces. Es el ÚNICO camino del pago
    (administración, admin de Django y cupones): al pagarse, los cupones que
    quedaban pendientes se anulan, así nadie paga dos veces la misma expensa.
    """
    if expensa.pagada:
        raise ValidationError('La expensa ya está pagada.')
    expensa.registrar_pago()
    anular_cupones_pendientes(expensa)
    return expensa


# ---------------------------------------------------------------------------
# Cupones de pago (simulados)
# ---------------------------------------------------------------------------

def anular_cupones_pendientes(expensa):
    return expensa.cupones.filter(estado=CuponPago.Estado.PENDIENTE).update(
        estado=CuponPago.Estado.ANULADO
    )


def codigo_de_cupon_libre():
    """Hay 10^10 códigos: repetir es casi imposible, pero si pasa se sortea otro."""
    while True:
        codigo = generar_codigo_cupon()
        if not CuponPago.objects.filter(codigo=codigo).exists():
            return codigo


@transaction.atomic
def generar_cupon(expensa, usuario):
    """
    Devuelve el cupón para pagar la expensa: el pendiente y vigente si ya hay uno
    (apretar dos veces no genera dos); si el pendiente venció, lo anula y crea otro.
    """
    if not puede_pagar_en_el_portal(usuario, expensa):
        raise PermissionDenied('No podés pagar expensas de esta unidad.')
    if expensa.pagada:
        raise ValidationError('La expensa ya está pagada: no hace falta un cupón.')
    pendiente = expensa.cupones.select_for_update().filter(estado=CuponPago.Estado.PENDIENTE).first()
    if pendiente is not None:
        if pendiente.vigente:
            return pendiente
        pendiente.estado = CuponPago.Estado.ANULADO
        pendiente.save(update_fields=['estado'])
    return CuponPago.objects.create(
        expensa=expensa, monto=expensa.monto, generado_por=usuario, codigo=codigo_de_cupon_libre(),
    )


@transaction.atomic
def pagar_cupon(cupon, usuario):
    """
    Pago simulado: marca el cupón pagado y registra el pago de la expensa con la
    fecha de hoy (vía registrar_pago). Si algo falla, no queda ninguno de los dos.
    """
    # select_for_update: un doble clic en "Pagar" no paga dos veces; el segundo
    # request espera y encuentra el cupón ya pagado.
    cupon = CuponPago.objects.select_for_update().select_related('expensa').get(pk=cupon.pk)
    if not puede_pagar_en_el_portal(usuario, cupon.expensa):
        raise PermissionDenied('No podés pagar expensas de esta unidad.')
    if cupon.estado == CuponPago.Estado.PAGADO:
        raise ValidationError('Este cupón ya fue pagado.')
    if cupon.estado == CuponPago.Estado.ANULADO:
        raise ValidationError('Este cupón fue anulado. Generá uno nuevo desde la expensa.')
    if cupon.vencido:
        raise ValidationError('El cupón venció. Generá uno nuevo desde la expensa.')

    # Primero el cupón (deja de estar pendiente) y después la expensa: así
    # registrar_pago anula los pendientes sin tocar a este.
    cupon.estado = CuponPago.Estado.PAGADO
    cupon.pagado_en = timezone.now()
    cupon.pagado_por = usuario
    cupon.save(update_fields=['estado', 'pagado_en', 'pagado_por'])
    registrar_pago(cupon.expensa)
    return cupon


def con_cupon_vigente(expensas):
    """Marca cada expensa con `tiene_cupon_vigente` (para el badge de Mis expensas)."""
    vigentes = CuponPago.objects.filter(
        expensa=OuterRef('pk'), estado=CuponPago.Estado.PENDIENTE, vence__gt=timezone.now(),
    )
    return expensas.annotate(tiene_cupon_vigente=Exists(vigentes))


def con_marca_de_detalle(expensas):
    """
    Marca cada expensa con `tiene_detalle` en la MISMA consulta (Exists), para que
    el listado no haga una consulta por fila al decidir si muestra "Editar".
    """
    return expensas.annotate(
        tiene_detalle=Exists(ItemExpensa.objects.filter(expensa=OuterRef('pk')))
    )


def nombre_de_usuario(usuario):
    """Cómo mostrar quién generó o pagó un cupón: su nombre según el rol."""
    if usuario is None:
        return '—'
    propietario = getattr(usuario, 'propietario', None)
    if propietario is not None:
        return propietario.nombre
    inquilino = usuario.inquilinos.order_by('-fecha_alta', '-pk').first()
    if inquilino is not None:
        return inquilino.nombre
    return usuario.get_full_name() or usuario.username


def deuda_de_unidad(unidad):
    """Suma de las expensas impagas de una unidad."""
    return sumar_montos(unidad.expensas.filter(pagada=False))


def sumar_montos(expensas):
    """
    Suma los montos con 2 decimales siempre. SQLite devuelve la suma sin la escala
    del campo (850000 en vez de 850000.00) y en pantalla saldría sin centavos.
    """
    total = expensas.aggregate(total=Sum('monto'))['total'] or Decimal('0')
    return total.quantize(CENTAVO)


def expensas_de_unidades(unidades):
    """Las expensas de esas unidades (y solo esas). El portal le pasa unidades_visibles()."""
    return (
        Expensa.objects.filter(unidad__in=unidades)
        .select_related('unidad')
        .order_by('-anio', '-mes', 'unidad__piso', 'unidad__depto')
    )


def filtrar_por_estado(expensas, estado):
    """Filtro del listado: 'pagadas', 'impagas' o cualquier otra cosa = todas."""
    if estado == 'pagadas':
        return expensas.filter(pagada=True)
    if estado == 'impagas':
        return expensas.filter(pagada=False)
    return expensas


def calcular_monto(gasto_total, porcentaje):
    """Parte del gasto que le toca a una unidad, redondeada al centavo."""
    return (gasto_total * porcentaje / 100).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def repartir_entre_gastos(montos_gastos, porcentaje, monto_unidad):
    """
    Reparte monto_unidad entre los gastos, de modo que la suma dé EXACTAMENTE
    monto_unidad (método del mayor resto):
    1. A cada gasto le toca gasto * porcentaje / 100, truncado al centavo.
    2. Por truncar se pierden unos centavos: se calcula cuántos faltan.
    3. Se reparten de a uno, primero a los gastos que más perdieron al truncar.
    Ej.: 3 gastos de $0,10 al 50% -> 0,05 + 0,05 + 0,05 = 0,15 (sin pérdida).
         3 gastos de $0,01 al 50% -> exactas 0,005 c/u; truncadas 0; monto 0,02
         (0,015 redondeado) -> faltan 2 centavos: 0,01 + 0,01 + 0,00.
    Faltan siempre entre 0 y len(montos) centavos: alcanza con uno por gasto.
    """
    exactas = [monto * porcentaje / 100 for monto in montos_gastos]
    partes = [exacta.quantize(CENTAVO, rounding=ROUND_DOWN) for exacta in exactas]
    faltan = int((monto_unidad - sum(partes, Decimal('0'))) / CENTAVO)
    if not 0 <= faltan <= len(partes):
        raise ValueError('El monto de la unidad no corresponde a esos gastos.')
    # sorted es estable: ante empates, recibe el centavo el gasto cargado primero.
    por_mayor_resto = sorted(range(len(partes)), key=lambda i: exactas[i] - partes[i], reverse=True)
    for i in por_mayor_resto[:faltan]:
        partes[i] += CENTAVO
    return partes


@dataclass
class ResultadoGeneracion:
    creadas: list = field(default_factory=list)
    salteadas: list = field(default_factory=list)       # ya tenían expensa del período
    sin_porcentaje: list = field(default_factory=list)  # porcentaje 0: no se les cobra


@transaction.atomic
def generar_expensas_del_mes(mes, anio):
    """
    Regla: los gastos del período se prorratean entre las unidades según su porcentaje.
    Cada expensa guarda su detalle (un ItemExpensa por gasto) y la suma de los ítems
    es exactamente el monto de la expensa.
    Las unidades que ya tienen expensa de ese período se saltean (no se duplica ni se pisa).
    Si algo falla, no se crea nada: ni expensas ni ítems (transacción atómica).
    """
    gastos = list(gastos_del_periodo(mes, anio))
    if not gastos:
        raise ValidationError(
            f'No hay gastos cargados para {mes:02d}/{anio}. Cargalos en "Gastos" antes de generar.'
        )
    montos_gastos = [gasto.monto for gasto in gastos]
    gasto_total = total_de_gastos(gastos)

    resultado = ResultadoGeneracion()
    con_expensa = set(
        Expensa.objects.filter(mes=mes, anio=anio).values_list('unidad_id', flat=True)
    )
    for unidad in Unidad.objects.select_related('titular'):
        if unidad.pk in con_expensa:
            resultado.salteadas.append(unidad)
            continue
        monto = calcular_monto(gasto_total, unidad.porcentaje)
        if monto <= 0:
            resultado.sin_porcentaje.append(unidad)
            continue
        expensa = crear_expensa(unidad, mes, anio, monto)
        partes = repartir_entre_gastos(montos_gastos, unidad.porcentaje, monto)
        ItemExpensa.objects.bulk_create([
            ItemExpensa(
                expensa=expensa,
                categoria=gasto.categoria,
                descripcion=gasto.descripcion,
                monto_gasto=gasto.monto,
                porcentaje=unidad.porcentaje,
                monto=parte,
            )
            for gasto, parte in zip(gastos, partes)
        ])
        resultado.creadas.append(expensa)
    return resultado


@dataclass
class DetalleExpensa:
    items: list
    total_edificio: Decimal | None   # None si la expensa no tiene detalle
    porcentaje: Decimal | None       # el APLICADO al generarla (None sin detalle)


def detalle_de_expensa(expensa):
    """Lo que muestran la pantalla de detalle y el PDF (una sola consulta)."""
    items = list(expensa.items.all())
    if not items:
        return DetalleExpensa(items=[], total_edificio=None, porcentaje=None)
    return DetalleExpensa(
        items=items,
        total_edificio=sum((item.monto_gasto for item in items), Decimal('0')).quantize(CENTAVO),
        porcentaje=items[0].porcentaje,
    )


# ---------------------------------------------------------------------------
# Gastos del edificio
# ---------------------------------------------------------------------------

def gastos_del_periodo(mes, anio):
    return Gasto.objects.filter(mes=mes, anio=anio).order_by('pk')


def total_de_gastos(gastos):
    """Suma de una lista de gastos ya cargada (sin otra consulta), con 2 decimales."""
    return sum((gasto.monto for gasto in gastos), Decimal('0')).quantize(CENTAVO)


def periodo_siguiente(mes, anio):
    """(4, 2026) para (3, 2026); (1, 2027) para (12, 2026)."""
    return (1, anio + 1) if mes == 12 else (mes + 1, anio)


def periodo_anterior(mes, anio):
    """(2, 2026) para (3, 2026); (12, 2026) para (1, 2027)."""
    return (12, anio - 1) if mes == 1 else (mes - 1, anio)


NOMBRES_MESES = dict(MESES)


@dataclass
class Periodo:
    mes: int
    anio: int

    @property
    def nombre(self):
        """'Enero 2027' (el año como texto: sin separador de miles)."""
        return f'{NOMBRES_MESES[self.mes]} {self.anio}'


@dataclass
class NavegacionPeriodo:
    """Lo que dibuja includes/navegador_periodo.html: el período y sus vecinos."""
    actual: Periodo
    anterior: Periodo
    siguiente: Periodo
    hoy: Periodo

    @property
    def es_hoy(self):
        return self.actual == self.hoy


def navegacion_de_periodo(mes, anio, hoy=None):
    hoy = hoy or timezone.localdate()
    return NavegacionPeriodo(
        actual=Periodo(mes, anio),
        anterior=Periodo(*periodo_anterior(mes, anio)),
        siguiente=Periodo(*periodo_siguiente(mes, anio)),
        hoy=Periodo(hoy.month, hoy.year),
    )


def periodo_emitido(mes, anio):
    """
    True si en ese período ya hay expensas CON detalle (ítems). Las expensas cargadas
    a mano, sin detalle, no cuentan: no usaron los gastos.
    """
    return ItemExpensa.objects.filter(expensa__mes=mes, expensa__anio=anio).exists()


def validar_periodo_abierto(mes, anio):
    """Regla: en un período ya emitido no se agregan, editan ni eliminan gastos."""
    if periodo_emitido(mes, anio):
        raise ValidationError(
            f'Las expensas de {mes:02d}/{anio} ya se generaron con su detalle de gastos: '
            'sus gastos no se pueden agregar, editar ni eliminar.'
        )


def validar_gasto_modificable(gasto):
    """
    Para editar o eliminar: se mira el período GUARDADO en la base, no el del
    formulario. Si no, se podría "sacar" un gasto de un período ya emitido
    cambiándole el mes.
    """
    if gasto.pk is None:
        return
    guardado = Gasto.objects.filter(pk=gasto.pk).values('mes', 'anio').first()
    if guardado is not None:
        validar_periodo_abierto(guardado['mes'], guardado['anio'])


@transaction.atomic
def guardar_gasto(gasto):
    """Alta o edición: el período original y el nuevo tienen que estar abiertos."""
    validar_gasto_modificable(gasto)
    validar_periodo_abierto(gasto.mes, gasto.anio)
    gasto.full_clean()
    gasto.save()
    return gasto


@transaction.atomic
def eliminar_gasto(gasto):
    validar_gasto_modificable(gasto)
    gasto.delete()


@dataclass
class ResumenGeneral:
    mes: int
    anio: int
    deuda_total: Decimal
    emitido_mes: Decimal
    cobrado_mes: Decimal
    porcentaje_cobrado: Decimal | None  # None si en el mes no se emitieron expensas
    cantidad_impagas: int
    unidades_al_dia: int
    total_unidades: int
    unidades_alquiladas: int            # con un inquilino activo
    impagas_antiguas: list


def resumen_general(hoy=None):
    """
    Indicadores del panel de inicio.
    - Cobranza del mes: por monto (no por cantidad), sobre las expensas del mes de `hoy`.
    - Unidad al día: no tiene ninguna expensa impaga, de ningún período.
    """
    hoy = hoy or timezone.localdate()
    impagas = Expensa.objects.filter(pagada=False)

    del_mes = Expensa.objects.filter(mes=hoy.month, anio=hoy.year).aggregate(
        emitido=Sum('monto'),
        cobrado=Sum('monto', filter=Q(pagada=True)),
    )
    emitido = (del_mes['emitido'] or Decimal('0')).quantize(CENTAVO)
    cobrado = (del_mes['cobrado'] or Decimal('0')).quantize(CENTAVO)
    porcentaje = (cobrado * 100 / emitido).quantize(Decimal('0.1')) if emitido else None

    total_unidades = Unidad.objects.count()
    unidades_con_deuda = impagas.values('unidad').distinct().count()

    return ResumenGeneral(
        mes=hoy.month,
        anio=hoy.year,
        deuda_total=sumar_montos(impagas),
        emitido_mes=emitido,
        cobrado_mes=cobrado,
        porcentaje_cobrado=porcentaje,
        cantidad_impagas=impagas.count(),
        unidades_al_dia=total_unidades - unidades_con_deuda,
        total_unidades=total_unidades,
        unidades_alquiladas=Unidad.objects.filter(inquilinos__activo=True).distinct().count(),
        impagas_antiguas=list(
            impagas.select_related('unidad__titular')
            .order_by('anio', 'mes', 'unidad__piso', 'unidad__depto')[:5]
        ),
    )


# ---------------------------------------------------------------------------
# Datos de los gráficos de anillo (el dibujo lo hace static/js/graficos.js)
# ---------------------------------------------------------------------------

MAXIMO_PORCIONES = 5                      # las 5 más grandes; el resto va a "Otros"
ETIQUETA_OTROS = 'Otros'
# Paleta del sitio: primario #0f4c5c, acento #e36414 y variantes. "Otros" en gris.
COLORES_CATEGORIAS = ['#0f4c5c', '#e36414', '#3f8496', '#f29b5f', '#8fbcc7']
COLOR_OTROS = '#adb5bd'
COLOR_COBRADO = '#2a9d8f'
COLOR_PENDIENTE = '#ced4da'


@dataclass
class Porcion:
    etiqueta: str
    monto: Decimal
    porcentaje: Decimal          # con un decimal; las porciones suman 100,0
    color: str


@dataclass
class Grafico:
    porciones: list
    resumen: str                 # texto para aria-label del canvas
    centro: str = ''             # texto en el medio del anillo (opcional)

    def datos(self):
        """Lo que viaja al JS con json_script (los Decimal como texto, sin perder centavos)."""
        return {
            'etiquetas': [p.etiqueta for p in self.porciones],
            'montos': [str(p.monto) for p in self.porciones],
            'porcentajes': [str(p.porcentaje) for p in self.porciones],
            'colores': [p.color for p in self.porciones],
        }


def porcentajes_que_suman_100(montos):
    """
    Porcentajes con un decimal que suman EXACTAMENTE 100,0 (método del mayor resto):
    se redondea todo para abajo y las décimas que faltan van a los que más
    perdieron al redondear. Redondeando cada uno por separado podría dar 99,9 o 100,1.
    """
    total = sum(montos, Decimal('0'))
    if total <= 0:
        return [Decimal('0.0')] * len(montos)
    decimas = [monto * 1000 / total for monto in montos]          # en décimas de punto
    enteras = [int(d) for d in decimas]
    faltan = 1000 - sum(enteras)
    por_resto = sorted(range(len(montos)), key=lambda i: decimas[i] - enteras[i], reverse=True)
    for i in por_resto[:faltan]:
        enteras[i] += 1
    return [(Decimal(e) / 10).quantize(Decimal('0.1')) for e in enteras]   # 60 -> 60.0


def texto_porcentaje(porcentaje):
    return f'{porcentaje:.1f}'.replace('.', ',')


def armar_resumen(titulo, porciones):
    partes = ', '.join(f'{p.etiqueta} {texto_porcentaje(p.porcentaje)} %' for p in porciones)
    return f'{titulo}: {partes}.'


def grafico_por_categoria(pares, titulo):
    """
    pares: (categoría, monto). Suma por categoría, ordena de mayor a menor y deja
    las 5 más grandes; el resto se suma en "Otros" (junto con la categoría real
    "Otros", si la hay: no aparecen dos porciones con el mismo nombre).
    None si no hay montos para graficar.
    """
    totales = {}
    for categoria, monto in pares:
        if monto and monto > 0:
            totales[categoria] = totales.get(categoria, Decimal('0')) + monto
    if not totales:
        return None
    ordenadas = sorted(totales.items(), key=lambda par: (-par[1], par[0]))
    principales, resto = ordenadas[:MAXIMO_PORCIONES], ordenadas[MAXIMO_PORCIONES:]
    if resto:
        principales = dict(principales)
        principales[ETIQUETA_OTROS] = (
            principales.get(ETIQUETA_OTROS, Decimal('0')) + sum((m for _, m in resto), Decimal('0'))
        )
        principales = sorted(principales.items(), key=lambda par: (-par[1], par[0]))

    porcentajes = porcentajes_que_suman_100([monto for _, monto in principales])
    colores = iter(COLORES_CATEGORIAS)
    porciones = [
        Porcion(
            etiqueta=etiqueta,
            monto=monto.quantize(CENTAVO),
            porcentaje=porcentaje,
            color=COLOR_OTROS if etiqueta == ETIQUETA_OTROS else next(colores),
        )
        for (etiqueta, monto), porcentaje in zip(principales, porcentajes)
    ]
    return Grafico(porciones=porciones, resumen=armar_resumen(titulo, porciones))


def grafico_gastos_del_periodo(gastos, mes, anio):
    """¿En qué se gastó? Los gastos del período por categoría."""
    return grafico_por_categoria(
        ((gasto.get_categoria_display(), gasto.monto) for gasto in gastos),
        f'Gastos de {mes:02d}/{anio}',
    )


def grafico_de_expensa(expensa, detalle):
    """A qué va la expensa: lo que le toca a la unidad por categoría. None sin detalle."""
    if not detalle.items:
        return None
    return grafico_por_categoria(
        ((item.get_categoria_display(), item.monto) for item in detalle.items),
        f'Expensa {expensa.periodo} de la unidad {expensa.unidad}',
    )


def grafico_cobranza(resumen):
    """
    Cobrado vs. pendiente del mes del resumen. El % cobrado es el mismo del panel
    (resumen.porcentaje_cobrado) y el pendiente, lo que falta para 100.
    None si en el mes no se emitieron expensas.
    """
    if resumen.porcentaje_cobrado is None:
        return None
    cobrado = resumen.porcentaje_cobrado
    porciones = [
        Porcion('Cobrado', resumen.cobrado_mes, cobrado, COLOR_COBRADO),
        Porcion('Pendiente', (resumen.emitido_mes - resumen.cobrado_mes).quantize(CENTAVO),
                Decimal('100.0') - cobrado, COLOR_PENDIENTE),
    ]
    return Grafico(
        porciones=porciones,
        resumen=armar_resumen(f'Cobranza de {resumen.mes:02d}/{resumen.anio}', porciones),
        centro=f'{texto_porcentaje(cobrado)} %',
    )
