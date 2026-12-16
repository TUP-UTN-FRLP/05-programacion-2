from django.db.models import F
from django.shortcuts import render


def inicio(request):
    total_medicamentos = 0
    total_proveedores = 0
    medicamentos_bajo_minimo = []

    try:
        from medicamentos.models import Medicamento  # type: ignore
        total_medicamentos = Medicamento.objects.count()
        medicamentos_bajo_minimo = Medicamento.objects.filter(
            stock__lt=F('stock_minimo')
        ).order_by('nombre')
    except ImportError:
        pass

    try:
        from proveedores.models import Proveedor  # type: ignore
        total_proveedores = Proveedor.objects.count()
    except ImportError:
        pass

    contexto = {
        'total_medicamentos': total_medicamentos,
        'total_proveedores': total_proveedores,
        'medicamentos_bajo_minimo': medicamentos_bajo_minimo,
        'cantidad_stock_bajo': len(medicamentos_bajo_minimo),
    }
    return render(request, 'inicio.html', contexto)