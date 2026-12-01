from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from api import servicio_inventario
from api.models import (
    Cotizacion,
    DetalleCotizacion,
    DetalleEntrada,
    Entrada,
    EstadoCotizacion,
    HistorialEstadoCotizacion,
    Moneda,
)


class MonedaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Moneda
        fields = ["id", "codigo", "nombre", "simbolo"]


class EstadoCotizacionSerializer(serializers.ModelSerializer):
    class Meta:
        model = EstadoCotizacion
        fields = ["id", "codigo", "descripcion", "permite_entrada"]


class DetalleCotizacionSerializer(serializers.ModelSerializer):
    producto_codigo = serializers.CharField(source="producto.codigo", read_only=True)
    producto_nombre = serializers.CharField(source="producto.nombre", read_only=True)

    class Meta:
        model = DetalleCotizacion
        fields = ["id", "producto", "producto_codigo", "producto_nombre", "cantidad", "precio_unitario"]
        extra_kwargs = {"cantidad": {"min_value": 1}, "precio_unitario": {"min_value": 0}}


class CotizacionSerializer(serializers.ModelSerializer):
    proveedor_nombre = serializers.CharField(source="proveedor.nombre", read_only=True)
    moneda_codigo = serializers.CharField(source="moneda.codigo", read_only=True)
    estado = serializers.CharField(source="estado.codigo", read_only=True)
    permite_entrada = serializers.BooleanField(source="estado.permite_entrada", read_only=True)
    creado_por_nombre = serializers.CharField(source="creado_por.nombre", read_only=True)
    detalles = DetalleCotizacionSerializer(many=True)

    class Meta:
        model = Cotizacion
        fields = [
            "id",
            "numero",
            "proveedor",
            "proveedor_nombre",
            "moneda",
            "moneda_codigo",
            "estado",
            "permite_entrada",
            "fecha",
            "observaciones",
            "detalles",
            "creado_por_nombre",
            "creado_en",
        ]
        extra_kwargs = {
            "observaciones": {"max_length": 500},
            "numero": {
                "validators": [UniqueValidator(Cotizacion.objects.all(), "Ya existe una cotización con este número.")],
            },
        }

    def validate_proveedor(self, proveedor):
        if not proveedor.activo:
            raise serializers.ValidationError("El proveedor está inactivo.")
        return proveedor

    def validate_fecha(self, fecha):
        if fecha > timezone.localdate():
            raise serializers.ValidationError("La fecha de la cotización no puede ser futura.")
        return fecha

    def validate_detalles(self, detalles):
        if not detalles:
            raise serializers.ValidationError("La cotización debe incluir al menos un producto.")
        productos = [detalle["producto"] for detalle in detalles]
        if len(productos) != len(set(productos)):
            raise serializers.ValidationError("Un producto aparece dos veces en la cotización.")
        for producto in productos:
            if not producto.activo:
                raise serializers.ValidationError(f"El producto {producto.nombre} está inactivo.")
        return detalles

    def validate(self, datos):
        if self.instance is not None and self.instance.estado.codigo != "REGISTRADA":
            raise serializers.ValidationError("Solo se puede editar una cotización REGISTRADA.")
        return datos

    @transaction.atomic
    def create(self, datos):
        detalles = datos.pop("detalles")
        usuario = self.context["request"].user
        try:
            estado = servicio_inventario.estado_cotizacion("REGISTRADA")
        except servicio_inventario.Rechazo as rechazo:
            raise serializers.ValidationError(rechazo.mensaje)

        cotizacion = Cotizacion.objects.create(**datos, estado=estado, creado_por=usuario)
        DetalleCotizacion.objects.bulk_create(DetalleCotizacion(cotizacion=cotizacion, **d) for d in detalles)
        HistorialEstadoCotizacion.objects.create(cotizacion=cotizacion, estado_nuevo=estado, usuario=usuario)
        return cotizacion

    @transaction.atomic
    def update(self, cotizacion, datos):
        detalles = datos.pop("detalles", None)
        cotizacion = super().update(cotizacion, datos)
        if detalles is not None:
            cotizacion.detalles.all().delete()
            DetalleCotizacion.objects.bulk_create(DetalleCotizacion(cotizacion=cotizacion, **d) for d in detalles)
        return cotizacion

    def to_representation(self, cotizacion):
        # Agrega a cada producto cuánto llegó y cuánto falta, y el total de la cotización.
        datos = super().to_representation(cotizacion)
        recibido = servicio_inventario.cantidades_recibidas(cotizacion)
        for detalle in datos["detalles"]:
            detalle["cantidad_recibida"] = recibido.get(detalle["producto"], 0)
            detalle["cantidad_pendiente"] = detalle["cantidad"] - detalle["cantidad_recibida"]
        datos["total"] = round(sum(d["cantidad"] * float(d["precio_unitario"]) for d in datos["detalles"]), 2)
        return datos


class DetalleEntradaSerializer(serializers.ModelSerializer):
    producto_nombre = serializers.CharField(source="producto.nombre", read_only=True)
    fecha_vencimiento = serializers.DateField(source="lote.fecha_vencimiento", read_only=True, default=None)

    class Meta:
        model = DetalleEntrada
        fields = ["producto", "producto_nombre", "cantidad", "fecha_vencimiento"]


class EntradaSerializer(serializers.ModelSerializer):
    cotizacion_numero = serializers.CharField(source="cotizacion.numero", read_only=True)
    proveedor_nombre = serializers.CharField(source="cotizacion.proveedor.nombre", read_only=True)
    usuario_nombre = serializers.CharField(source="usuario.nombre", read_only=True)
    detalles = DetalleEntradaSerializer(many=True, read_only=True)

    class Meta:
        model = Entrada
        fields = [
            "id",
            "cotizacion",
            "cotizacion_numero",
            "proveedor_nombre",
            "usuario_nombre",
            "fecha",
            "observaciones",
            "detalles",
        ]

