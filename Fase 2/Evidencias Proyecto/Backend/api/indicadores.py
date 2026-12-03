"""Indicadores del negocio (dashboard de Inicio y herramienta del asistente IA). Solo leen datos."""

from datetime import timedelta

from django.utils import timezone

from api.models import DetalleCotizacion, DetalleEntrada, Lote, Movimiento, Producto, TipoCambio


def _variacion(actual, anterior):
    """Compara dos períodos: devuelve los dos valores y el cambio en % (None si antes no hubo nada)."""
    return {"actual": actual, "anterior": anterior, "variacion": round((actual - anterior) * 100 / anterior) if anterior else None}


def _suma(datos, desde, hasta):
    return sum(valor for dia, valor in datos if desde <= dia < hasta)


def calcular_indicadores():
    """Indicadores para decidir: cuánto se invierte en compras, cuánto sale, qué se mueve y qué está detenido.
    Solo lee datos. Los montos son en pesos, al costo de la cotización de cada entrada."""
    hoy = timezone.localdate()

    # Costo de compra de cada producto en cada cotización, convertido a CLP con el último tipo de cambio guardado.
    tipos = {}
    for tipo in TipoCambio.objects.filter(moneda_destino__codigo="CLP").order_by("fecha"):
        tipos[tipo.moneda_origen.codigo] = tipo.valor
    precios = {}
    for d in DetalleCotizacion.objects.select_related("cotizacion__moneda"):
        factor = 1 if d.cotizacion.moneda.codigo == "CLP" else tipos.get(d.cotizacion.moneda.codigo, 0)
        precios[(d.cotizacion_id, d.producto_id)] = d.precio_unitario * factor

    # (día, monto) de cada línea de entrada y (día, unidades) de cada salida.
    compras, unidades_entrada = [], []
    for d in DetalleEntrada.objects.select_related("entrada"):
        dia = timezone.localdate(d.entrada.fecha)
        compras.append((dia, int(d.cantidad * precios.get((d.entrada.cotizacion_id, d.producto_id), 0))))
        unidades_entrada.append((dia, d.cantidad))
    salidas = [(timezone.localdate(m.fecha), m.cantidad, m.producto_id) for m in Movimiento.objects.filter(tipo="SALIDA")]
    unidades_salida = [(dia, cantidad) for dia, cantidad, _ in salidas]

    # Hoy vs ayer, últimos 7 días vs los 7 anteriores, últimos 30 vs los 30 anteriores.
    manana = hoy + timedelta(days=1)
    periodos = {}
    for clave, dias in (("hoy", 1), ("semana", 7), ("mes", 30)):
        desde, antes = manana - timedelta(days=dias), manana - timedelta(days=2 * dias)
        periodos[clave] = {
            "inversion": _variacion(_suma(compras, desde, manana), _suma(compras, antes, desde)),
            "salidas": _variacion(_suma(unidades_salida, desde, manana), _suma(unidades_salida, antes, desde)),
        }

    # Últimos 6 meses calendario, del más antiguo al actual.
    meses = []
    for atras in range(5, -1, -1):
        anio, mes = divmod(hoy.year * 12 + hoy.month - 1 - atras, 12)
        inicio = hoy.replace(year=anio, month=mes + 1, day=1)
        fin = (inicio + timedelta(days=32)).replace(day=1)
        meses.append({
            "mes": inicio.isoformat()[:7],
            "inversion": _suma(compras, inicio, fin),
            "entradas": _suma(unidades_entrada, inicio, fin),
            "salidas": _suma(unidades_salida, inicio, fin),
        })

    # Valor del inventario: unidades de cada lote al costo con que llegaron (sin entrada: precio de referencia).
    valor_producto = {}
    for lote in Lote.objects.filter(cantidad_actual__gt=0).select_related("detalle_entrada__entrada", "producto"):
        detalle = lote.detalle_entrada
        costo = precios.get((detalle.entrada.cotizacion_id, lote.producto_id), 0) if detalle else lote.producto.precio_referencia
        valor_producto[lote.producto_id] = valor_producto.get(lote.producto_id, 0) + int(lote.cantidad_actual * costo)

    # Lo que más salió en 30 días y para cuántos días alcanza el stock a ese ritmo.
    hace_30 = manana - timedelta(days=30)
    vendido = {}
    for dia, cantidad, producto_id in salidas:
        if dia >= hace_30:
            vendido[producto_id] = vendido.get(producto_id, 0) + cantidad
    productos = Producto.objects.filter(activo=True).select_related("stock")
    stock = {p.id: (p.stock.cantidad if hasattr(p, "stock") else 0) for p in productos}
    mas_vendidos = [
        {"codigo": p.codigo, "nombre": p.nombre, "unidades": vendido[p.id], "stock": stock[p.id],
         "cobertura_dias": round(stock[p.id] / (vendido[p.id] / 30))}
        for p in sorted((p for p in productos if p.id in vendido), key=lambda p: -vendido[p.id])[:5]
    ]
    detenidos = [
        {"codigo": p.codigo, "nombre": p.nombre, "stock": stock[p.id], "valor": valor_producto.get(p.id, 0)}
        for p in productos if stock[p.id] > 0 and p.id not in vendido
    ]

    return {
        "periodos": periodos,
        "meses": meses,
        "valor_inventario": sum(valor_producto.values()),
        "mas_vendidos": mas_vendidos,
        "stock_detenido": sorted(detenidos, key=lambda d: -d["valor"]),
        "valor_detenido": sum(d["valor"] for d in detenidos),
    }
