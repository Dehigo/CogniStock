from django.db import transaction
from django.db.models import F, Q, ProtectedError
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response

from api import servicio_inventario
from api.bitacora import registrar_en_bitacora
from api.models import CategoriaProducto, Lote, Producto, Proveedor, Stock, Ubicacion
from api.permissions import EsAdministrador, PuedeGestionarInventario, PuedeRegistrarSalidas
from api.serializers import (
    CategoriaSerializer,
    LoteSerializer,
    ProductoQrSerializer,
    ProductoSerializer,
    ProveedorSerializer,
    UbicacionSerializer,
)
from api.servicio_inventario import Rechazo


def respuesta_rechazo(rechazo):
    datos = {"detail": rechazo.mensaje, "resultado": rechazo.codigo, **rechazo.extra}
    return Response(datos, status=rechazo.http)


@api_view(["GET"])
@permission_classes([PuedeRegistrarSalidas])
def producto_por_qr(request):
    try:
        producto = servicio_inventario.buscar_producto_por_qr(request.query_params.get("codigo_qr"))
    except Rechazo as rechazo:
        return respuesta_rechazo(rechazo)
    return Response(ProductoQrSerializer(producto).data)


@api_view(["POST"])
@permission_classes([PuedeRegistrarSalidas])
def registrar_salida(request):
    datos = request.data
    try:
        salida, stock_restante, vencidas = servicio_inventario.registrar_salida(
            request.user, datos.get("codigo_qr"), datos.get("cantidad"), datos.get("observaciones")
        )
    except Rechazo as rechazo:
        producto_id = rechazo.producto.id if rechazo.producto else None
        detalle = {"codigo_qr": datos.get("codigo_qr"), "cantidad": datos.get("cantidad"), **rechazo.extra}
        registrar_en_bitacora(request, f"SALIDA_RECHAZADA_{rechazo.codigo}", request.user, "salidas", producto_id, detalle)
        return respuesta_rechazo(rechazo)

    linea = salida.detalles.select_related("producto").get()
    detalle = {"producto_id": linea.producto.id, "cantidad": linea.cantidad, "stock_restante": stock_restante}
    registrar_en_bitacora(request, "SALIDA_REGISTRADA", request.user, "salidas", salida.id, detalle)
    return Response(
        {
            "detail": "Salida registrada correctamente.",
            "resultado": "OK",
            "salida_id": salida.id,
            "producto": linea.producto.nombre,
            "cantidad": linea.cantidad,
            "stock_restante": stock_restante,
            # Se avisa, pero no se bloquea: quien despacha decide (propuesta RB-P10).
            "advertencia": f"{vencidas} unidad(es) salieron de un lote vencido." if vencidas else "",
        },
        status=status.HTTP_201_CREATED,
    )


class CategoriaViewSet(viewsets.ModelViewSet):
    serializer_class = CategoriaSerializer
    permission_classes = [PuedeGestionarInventario]
    http_method_names = ["get", "post", "patch", "delete"]

    def get_queryset(self):
        categorias = CategoriaProducto.objects.order_by("nombre")

        activo = self.request.query_params.get("activo")
        if activo in ("true", "false"):
            categorias = categorias.filter(activo=activo == "true")

        return categorias

    def perform_create(self, serializer):
        categoria = serializer.save()
        registrar_en_bitacora(self.request, "CATEGORIA_CREADA", self.request.user, "categorias", categoria.id)

    def perform_update(self, serializer):
        categoria = serializer.save()
        registrar_en_bitacora(self.request, "CATEGORIA_EDITADA", self.request.user, "categorias", categoria.id)

    def destroy(self, request, *args, **kwargs):
        categoria = self.get_object()
        categoria.activo = False
        categoria.save(update_fields=["activo"])
        registrar_en_bitacora(request, "CATEGORIA_DESACTIVADA", request.user, "categorias", categoria.id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class UbicacionViewSet(viewsets.ModelViewSet):
    serializer_class = UbicacionSerializer
    permission_classes = [PuedeGestionarInventario]
    http_method_names = ["get", "post", "patch", "delete"]

    def get_queryset(self):
        ubicaciones = Ubicacion.objects.order_by("nombre")
        activo = self.request.query_params.get("activo")
        if activo in ("true", "false"):
            ubicaciones = ubicaciones.filter(activo=activo == "true")
        return ubicaciones

    def perform_create(self, serializer):
        ubicacion = serializer.save()
        registrar_en_bitacora(self.request, "UBICACION_CREADA", self.request.user, "ubicaciones", ubicacion.id)

    def perform_update(self, serializer):
        ubicacion = serializer.save()
        registrar_en_bitacora(self.request, "UBICACION_EDITADA", self.request.user, "ubicaciones", ubicacion.id)

    def destroy(self, request, *args, **kwargs):
        ubicacion = self.get_object()
        ubicacion.activo = False
        ubicacion.save(update_fields=["activo"])
        registrar_en_bitacora(request, "UBICACION_DESACTIVADA", request.user, "ubicaciones", ubicacion.id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class LoteViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Solo lectura: los lotes los crean las entradas y los descuentan las salidas (servicio central)."""

    serializer_class = LoteSerializer
    permission_classes = [PuedeGestionarInventario]

    def get_queryset(self):
        # Solo lotes con unidades, ordenados por vencimiento (los que no vencen, al final).
        lotes = Lote.objects.select_related("producto__ubicacion").filter(cantidad_actual__gt=0)
        lotes = lotes.order_by(F("fecha_vencimiento").asc(nulls_last=True), "fecha_llegada")
        parametros = self.request.query_params

        producto = parametros.get("producto", "")
        if producto.isdigit():
            lotes = lotes.filter(producto_id=producto)

        estado = parametros.get("estado")
        if estado == "vencidos":
            lotes = lotes.filter(fecha_vencimiento__lt=timezone.localdate())
        elif estado == "por_vencer":
            lotes = lotes.filter(
                fecha_vencimiento__gte=timezone.localdate(),
                fecha_vencimiento__lte=servicio_inventario.limite_aviso_vencimiento(),
            )
        return lotes[:500]


class ProductoViewSet(viewsets.ModelViewSet):
    serializer_class = ProductoSerializer
    permission_classes = [PuedeGestionarInventario]
    http_method_names = ["get", "post", "patch", "delete"]

    def get_queryset(self):
        productos = Producto.objects.select_related("categoria", "ubicacion", "stock").order_by("nombre")
        parametros = self.request.query_params

        buscar = parametros.get("buscar", "").strip()
        if buscar:
            productos = productos.filter(Q(nombre__icontains=buscar) | Q(codigo__icontains=buscar))

        categoria = parametros.get("categoria")
        if categoria and categoria.isdigit():
            productos = productos.filter(categoria_id=categoria)

        activo = parametros.get("activo")
        if activo in ("true", "false"):
            productos = productos.filter(activo=activo == "true")

        ubicacion = parametros.get("ubicacion")
        if ubicacion and ubicacion.isdigit():
            productos = productos.filter(ubicacion_id=ubicacion)

        if parametros.get("stock_bajo") == "true":
            productos = productos.filter(stock__cantidad__lt=F("stock_minimo"))

        return productos

    @transaction.atomic
    def perform_create(self, serializer):
        producto = serializer.save()
        Stock.objects.create(producto=producto, cantidad=0)
        registrar_en_bitacora(self.request, "PRODUCTO_CREADO", self.request.user, "productos", producto.id)

    def perform_update(self, serializer):
        producto = serializer.save()
        registrar_en_bitacora(self.request, "PRODUCTO_EDITADO", self.request.user, "productos", producto.id)

    def destroy(self, request, *args, **kwargs):
        producto = self.get_object()
        producto.activo = False
        producto.save(update_fields=["activo"])
        registrar_en_bitacora(request, "PRODUCTO_DESACTIVADO", request.user, "productos", producto.id)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["delete"], url_path="eliminar", permission_classes=[EsAdministrador])
    def eliminar_definitivo(self, request, pk=None):
        producto = self.get_object()
        producto_id = producto.id
        detalle = {"codigo": producto.codigo, "nombre": producto.nombre, "categoria_id": producto.categoria_id}

        try:
            producto.delete()
        except ProtectedError:
            return Response(
                {
                    "detail": "No se puede eliminar el producto porque hay registros relacionados (movimientos, entradas, salidas, cotizaciones, alertas u otros). Desactívalo o elimina primero esos registros.",
                    "resultado": "PRODUCTO_EN_USO",
                },
                status=status.HTTP_409_CONFLICT,
            )

        registrar_en_bitacora(request, "PRODUCTO_ELIMINADO", request.user, "productos", producto_id, detalle)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProveedorViewSet(viewsets.ModelViewSet):
    serializer_class = ProveedorSerializer
    permission_classes = [PuedeGestionarInventario]
    http_method_names = ["get", "post", "patch", "delete"]

    def get_queryset(self):
        proveedores = Proveedor.objects.order_by("nombre")
        parametros = self.request.query_params

        buscar = parametros.get("buscar", "").strip()
        if buscar:
            proveedores = proveedores.filter(Q(nombre__icontains=buscar) | Q(rut__icontains=buscar))

        activo = parametros.get("activo")
        if activo in ("true", "false"):
            proveedores = proveedores.filter(activo=activo == "true")

        return proveedores

    def perform_create(self, serializer):
        proveedor = serializer.save()
        registrar_en_bitacora(self.request, "PROVEEDOR_CREADO", self.request.user, "proveedores", proveedor.id)

    def perform_update(self, serializer):
        proveedor = serializer.save()
        registrar_en_bitacora(self.request, "PROVEEDOR_EDITADO", self.request.user, "proveedores", proveedor.id)

    def destroy(self, request, *args, **kwargs):
        proveedor = self.get_object()
        proveedor.activo = False
        proveedor.save(update_fields=["activo"])
        registrar_en_bitacora(request, "PROVEEDOR_DESACTIVADO", request.user, "proveedores", proveedor.id)
        return Response(status=status.HTTP_204_NO_CONTENT)
