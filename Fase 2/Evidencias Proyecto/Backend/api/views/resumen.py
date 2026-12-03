from django.db.models import F
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from api import servicio_inventario
from api.models import AlertaStock, Cotizacion, Lote, Movimiento, Producto
from api.indicadores import calcular_indicadores
from api.permissions import GestionaInventario, PuedeGestionarInventario


@api_view(["GET"])
@permission_classes([PuedeGestionarInventario])
def resumen(request):
    """Números para la pantalla de inicio del encargado: lo que necesita atención hoy."""
    hoy = timezone.localdate()
    movimientos_hoy = Movimiento.objects.filter(fecha__date=hoy)
    lotes_con_stock = Lote.objects.filter(cantidad_actual__gt=0, fecha_vencimiento__isnull=False)
    stock_bajo = Producto.objects.filter(activo=True, stock__cantidad__lt=F("stock_minimo")).order_by("stock__cantidad")

    return Response(
        {
            "stock_bajo": stock_bajo.count(),
            "alertas_activas": AlertaStock.objects.filter(estado="ACTIVA").count(),
            "cotizaciones_por_aprobar": Cotizacion.objects.filter(estado__codigo="REGISTRADA").count(),
            "cotizaciones_por_recibir": Cotizacion.objects.filter(estado__codigo="APROBADA").count(),
            "lotes_vencidos": lotes_con_stock.filter(fecha_vencimiento__lt=hoy).count(),
            "lotes_por_vencer": lotes_con_stock.filter(
                fecha_vencimiento__gte=hoy, fecha_vencimiento__lte=servicio_inventario.limite_aviso_vencimiento()
            ).count(),
            "entradas_hoy": movimientos_hoy.filter(tipo="ENTRADA").count(),
            "salidas_hoy": movimientos_hoy.filter(tipo="SALIDA").count(),
            "productos_criticos": [
                {"codigo": p.codigo, "nombre": p.nombre, "stock": p.stock.cantidad, "minimo": p.stock_minimo}
                for p in stock_bajo.select_related("stock")[:5]
            ],
        }
    )


@api_view(["GET"])
@permission_classes([GestionaInventario])
def indicadores_negocio(request):
    """Indicadores del negocio para el dashboard. Tienen montos, por eso solo los ve el administrador o el encargado."""
    return Response(calcular_indicadores())
