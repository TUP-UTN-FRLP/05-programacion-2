from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render
from obras.models import Edificio, Unidad


@login_required
def inicio(request):
    """
    Directorio público del portal.
    Lista todos los edificios y sus unidades cargadas para dar acceso a la vista del comprador.
    """
    edificios = Edificio.objects.prefetch_related('unidades__comprador', 'unidades__pagos').all()
    return render(request, 'portal/inicio.html', {'edificios': edificios})


def _construir_timeline(unidad, pagos):
    """Genera la serie cronológica de avance de obra (%) y avance de pago (%)."""
    fechas = set()
    if unidad.fecha_inicio_pagos:
        fechas.add(unidad.fecha_inicio_pagos)
    if unidad.ultimo_certificado:
        fechas.add(unidad.ultimo_certificado)
    for p in pagos:
        fechas.add(p.fecha_pago)

    if not fechas:
        return []

    fechas_ordenadas = sorted(fechas)
    fecha_inicio = unidad.fecha_inicio_pagos or fechas_ordenadas[0]
    puntos = []

    for f in fechas_ordenadas:
        if unidad.tiene_contrato and unidad.precio_usd > 0:
            base_anticipo = float(unidad.monto_anticipo_usd) if (not unidad.fecha_inicio_pagos or f >= unidad.fecha_inicio_pagos) else 0.0
            acumulado = base_anticipo + sum(float(p.monto_usd) for p in pagos if p.fecha_pago <= f)
            pago_pct = round(min(100.0, (acumulado / unidad.precio_usd) * 100.0), 1)
        else:
            pago_pct = None

        if unidad.ultimo_certificado:
            if f >= unidad.ultimo_certificado:
                obra_pct = unidad.avance_obra
            elif f == fecha_inicio:
                obra_pct = 0.0
            else:
                obra_pct = None
        else:
            obra_pct = 0.0 if f == fecha_inicio else None

        puntos.append({
            'fecha': f.strftime('%d/%m/%Y'),
            'obra': obra_pct,
            'pago': pago_pct,
        })

    return puntos


def detalle_unidad(request, token):
    """
    Vista pública del comprador por enlace único (UUID):
    muestra avance por rubro, plano con llenado semitransparente, gráfico temporal, grilla de cuotas y recibos.
    """
    unidad = get_object_or_404(
        Unidad.objects.select_related('edificio', 'comprador').prefetch_related('pagos'),
        token_acceso=token,
    )
    edificio = unidad.edificio
    pagos = list(unidad.pagos.all())
    obra_data = {
        'avanceUnidad': unidad.avance_obra,
        'avanceEdificio': edificio.avance_total,
        'timeline': _construir_timeline(unidad, pagos),
        'etapas': [
            {'n': 'Obra gris', 'peso': 40, 'av': unidad.av_obra_gris, 'd': 'Estructura, mampostería y losas'},
            {'n': 'Instalaciones', 'peso': 25, 'av': unidad.av_instalaciones, 'd': 'Sanitaria, eléctrica, gas y calefacción'},
            {'n': 'Interior', 'peso': 20, 'av': unidad.av_interior, 'd': 'Revoques, contrapisos y cielorrasos'},
            {'n': 'Terminaciones', 'peso': 15, 'av': unidad.av_terminaciones, 'd': 'Pisos, aberturas, pintura y artefactos'},
        ],
    }
    inicio_pagos = unidad.fecha_inicio_pagos
    primer_mes = [inicio_pagos.year, inicio_pagos.month - 1] if inicio_pagos else [2025, 0]
    unidad_data = {
        'cuotas': unidad.cuotas_totales or 0,
        'pagadas': unidad.cuotas_pagadas,
        'primerMes': primer_mes,
    }
    return render(request, 'portal/portal_comprador.html', {
        'edificio': edificio,
        'unidad': unidad,
        'es_archivado': edificio.es_archivado,
        'obra_data': obra_data,
        'unidad_data': unidad_data,
        'pagos': unidad.pagos.all(),
    })
