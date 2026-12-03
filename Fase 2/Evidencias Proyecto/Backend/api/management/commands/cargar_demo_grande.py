"""Datos de demostración en volumen: un año de operación de una ferretería mediana.

Primero carga la demo normal (cargar_demo) y después agrega catálogo, proveedores, usuarios y 12 meses de
compras y ventas. Todo pasa por el servicio central de inventario, igual que desde la web:
cotización aprobada → entrada con lotes → salidas FEFO, con sus movimientos y alertas.
Al final se cambia la fecha de cada operación al día en que "ocurrió".
"""
import random
from datetime import datetime, time, timedelta

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from api import servicio_inventario
from api.models import (
    AlertaStock,
    BitacoraAuditoria,
    CategoriaProducto,
    Cotizacion,
    DetalleCotizacion,
    Entrada,
    EscaneoQR,
    HistorialEstadoCotizacion,
    Lote,
    Moneda,
    Movimiento,
    Producto,
    Proveedor,
    ProveedorProducto,
    Rol,
    Salida,
    Stock,
    Ubicacion,
    Usuario,
)

from .cargar_demo import CLAVE

MESES = 12
azar = random.Random(2026)  # misma semilla: siempre se generan los mismos datos

USUARIOS = [
    ("camila.rojas@cognistock.cl", "Camila Rojas", Rol.ENCARGADO),
    ("matias.soto@cognistock.cl", "Matías Soto", Rol.ENCARGADO),
    ("valentina.munoz@cognistock.cl", "Valentina Muñoz", Rol.OPERATIVO),
    ("benjamin.diaz@cognistock.cl", "Benjamín Díaz", Rol.OPERATIVO),
    ("fernanda.perez@cognistock.cl", "Fernanda Pérez", Rol.OPERATIVO),
    ("joaquin.silva@cognistock.cl", "Joaquín Silva", Rol.OPERATIVO),
    ("antonia.morales@cognistock.cl", "Antonia Morales", Rol.OPERATIVO),
]

# nombre, rut sin dígito verificador, email, teléfono
PROVEEDORES = [
    ("Sodimac Empresas S.A.", 96792430, "empresas@sodimac.cl", "+56226387000"),
    ("Imperial Distribución SpA", 76821330, "ventas@imperialdist.cl", "+56224405000"),
    ("Pinturas Tricolor Ltda.", 92334000, "pedidos@tricolor.cl", "+56225406000"),
    ("Ferretería Industrial Maipo", 77412650, "contacto@fimaipo.cl", "+56228591234"),
    ("Seguridad Total Chile SpA", 76998120, "ventas@seguridadtotal.cl", "+56229874455"),
    ("Eléctrica Los Andes Ltda.", 78345110, "comercial@electricaandes.cl", "+56227712300"),
    ("Gasfitería Central SpA", 76554980, "pedidos@gasfcentral.cl", "+56226653210"),
]

# categoría: (ubicación, proveedor, días hasta vencer o None, [(nombre, precio de venta, unidades al mes, stock mínimo)])
CATALOGO = {
    "Herramientas eléctricas": ("Bodega 1 - Pasillo C - Estante 1", "Sodimac Empresas S.A.", None, [
        ("Taladro inalámbrico 18 V", 69990, 6, 2), ("Esmeril angular 4 1/2\"", 34990, 8, 3),
        ("Sierra circular 1400 W", 79990, 3, 1), ("Lijadora orbital 300 W", 29990, 4, 2),
        ("Atornillador inalámbrico 12 V", 39990, 7, 2), ("Rotomartillo SDS 800 W", 89990, 3, 1),
        ("Pistola de calor 2000 W", 24990, 5, 2), ("Caladora 500 W", 32990, 4, 2),
    ]),
    "Herramientas manuales": ("Bodega 1 - Pasillo A - Estante 3", "Imperial Distribución SpA", None, [
        ("Alicate universal 8\"", 6990, 18, 6), ("Llave ajustable 10\"", 8490, 14, 5),
        ("Huincha de medir 5 m", 4990, 30, 10), ("Nivel de aluminio 60 cm", 9990, 10, 4),
        ("Serrucho carpintero 20\"", 11990, 8, 3), ("Juego de llaves Allen 9 piezas", 5990, 16, 5),
        ("Formón 3/4\"", 4490, 9, 3), ("Cuchillo cartonero reforzado", 2990, 35, 12),
        ("Llana dentada 10 mm", 5490, 11, 4),
    ]),
    "Fijaciones": ("Bodega 1 - Pasillo A - Estante 4", "Ferretería Industrial Maipo", None, [
        ("Tornillos autoperforantes caja 100", 4290, 60, 20), ("Pernos hexagonales 3/8\" x 2\" (25 u.)", 5990, 25, 8),
        ("Tarugos 6 mm bolsa 100", 2990, 55, 20), ("Clavos 3 pulgadas caja 1 kg", 2690, 70, 25),
        ("Tuercas 3/8\" bolsa 50", 3490, 28, 10), ("Golillas planas 3/8\" bolsa 50", 2490, 26, 10),
        ("Abrazaderas metálicas 1\" (10 u.)", 3990, 20, 8), ("Tornillos madera 1 1/2\" caja 200", 4990, 40, 15),
    ]),
    "Pinturas y adhesivos": ("Bodega 1 - Pasillo B - Estante 2", "Pinturas Tricolor Ltda.", 150, [
        ("Esmalte sintético blanco 1/4 gal", 9990, 22, 8), ("Látex interior color hueso 1 gal", 16990, 18, 6),
        ("Barniz marino 1/4 gal", 11990, 10, 4), ("Anticorrosivo rojo 1/4 gal", 8990, 14, 5),
        ("Diluyente sintético 1 L", 3990, 30, 10), ("Silicona transparente 280 ml", 3490, 45, 15),
        ("Adhesivo de montaje 370 g", 4990, 25, 8), ("Pegamento PVC 240 cc", 3290, 30, 10),
        ("Rodillo antigota 9\"", 4490, 20, 6),
    ]),
    "Seguridad industrial": ("Bodega 2 - Estante 2", "Seguridad Total Chile SpA", None, [
        ("Casco de seguridad blanco", 6990, 15, 5), ("Zapatos de seguridad punta acero", 34990, 8, 3),
        ("Mascarilla N95 (caja 10)", 9990, 25, 8), ("Protector auditivo tipo copa", 7990, 10, 4),
        ("Chaleco reflectante", 3990, 22, 8), ("Guantes nitrilo (par)", 1990, 80, 30),
        ("Arnés de seguridad", 49990, 3, 1),
    ]),
    "Electricidad": ("Bodega 2 - Estante 3", "Eléctrica Los Andes Ltda.", None, [
        ("Cable THHN 12 AWG rollo 100 m", 54990, 5, 2), ("Interruptor simple", 2490, 40, 15),
        ("Enchufe doble con tierra", 2990, 45, 15), ("Ampolleta LED 12 W", 1990, 90, 30),
        ("Alargador 5 m 3 tomas", 6990, 20, 6), ("Huincha aisladora 20 m", 990, 70, 25),
        ("Automático 16 A", 5990, 15, 5), ("Tubo conduit 20 mm x 3 m", 1490, 50, 20),
    ]),
    "Gasfitería": ("Bodega 2 - Estante 4", "Gasfitería Central SpA", None, [
        ("Tubo PVC sanitario 110 mm x 3 m", 8990, 12, 4), ("Codo PVC 110 mm", 1490, 30, 10),
        ("Llave de paso 1/2\"", 5990, 18, 6), ("Flexible de agua 40 cm", 2990, 35, 12),
        ("Teflón 12 mm x 10 m", 590, 120, 40), ("Sifón lavaplatos", 4990, 14, 5),
        ("Monomando lavamanos", 29990, 4, 2),
    ]),
    "Jardín": ("Bodega 3 - Patio techado", "Sodimac Empresas S.A.", 365, [
        ("Manguera reforzada 15 m", 12990, 10, 4), ("Pala punta huevo", 11990, 7, 3),
        ("Tijera de podar", 8990, 9, 3), ("Tierra de hoja 50 L", 3990, 40, 12),
        ("Fertilizante universal 1 kg", 5490, 18, 6),
    ]),
}

# Productos que se dejan de vender hace dos meses (aparecen en "Stock sin movimiento").
DETENIDOS = {"Sierra circular 1400 W", "Barniz marino 1/4 gal", "Arnés de seguridad", "Monomando lavamanos"}
# Productos cuya compra de este mes no llegó: quedan bajo el mínimo y generan alertas.
SIN_REPOSICION = {"Guantes nitrilo (par)", "Teflón 12 mm x 10 m", "Huincha de medir 5 m", "Silicona transparente 280 ml"}
# Días del mes con ventas (cada dos o tres días).
DIAS_VENTA = (2, 4, 6, 9, 11, 13, 16, 18, 20, 23, 25, 27, 29)

# Lo que se crea y el campo de fecha que se mueve al día en que ocurrió.
CAMPOS_FECHA = [(Cotizacion, "creado_en"), (HistorialEstadoCotizacion, "fecha"), (Entrada, "fecha"), (Lote, "fecha_llegada"),
                (Salida, "fecha"), (Movimiento, "fecha"), (AlertaStock, "creada_en"), (EscaneoQR, "fecha"),
                (BitacoraAuditoria, "fecha")]


class Command(BaseCommand):
    help = "Carga un año de datos de demostración (catálogo, proveedores, usuarios, compras y ventas). Con --reiniciar borra TODA la base antes."

    def add_arguments(self, parser):
        parser.add_argument("--reiniciar", action="store_true", help="Borra todos los datos de la base antes de cargar.")

    def handle(self, *args, **options):
        call_command("cargar_demo", reiniciar=options["reiniciar"], stdout=self.stdout)
        if Producto.objects.filter(nombre="Taladro inalámbrico 18 V").exists():
            self.stdout.write("Los datos en volumen ya estaban cargados. Usa --reiniciar para empezar de cero.")
            return
        self.stdout.write("Generando un año de operación (toma alrededor de un minuto)...")
        with transaction.atomic():
            self.cargar()
        self.stdout.write(self.style.SUCCESS(
            f"Listo: {Producto.objects.count()} productos, {Proveedor.objects.count()} proveedores, "
            f"{Usuario.objects.count()} usuarios, {Cotizacion.objects.count()} cotizaciones y "
            f"{Movimiento.objects.count()} movimientos. Contraseña de todos los usuarios: {CLAVE}"
        ))

    def cargar(self):
        encargados = list(Usuario.objects.filter(rol__nombre=Rol.ENCARGADO))
        vendedores = list(Usuario.objects.filter(rol__nombre=Rol.OPERATIVO))
        for email, nombre, rol in USUARIOS:
            usuario = Usuario.objects.create_user(email, CLAVE, nombre=nombre, rol=Rol.objects.get(nombre=rol))
            (encargados if rol == Rol.ENCARGADO else vendedores).append(usuario)

        proveedores = {
            nombre: Proveedor.objects.create(nombre=nombre, rut=f"{rut}-{digito_verificador(rut)}", email=email, telefono=fono)
            for nombre, rut, email, fono in PROVEEDORES
        }

        # Catálogo: cada producto con su código, QR, ubicación, proveedor y costo (~62% del precio de venta).
        productos = []
        for n_categoria, (categoria, (ubicacion, proveedor, vida, items)) in enumerate(CATALOGO.items(), start=1):
            cat = CategoriaProducto.objects.get_or_create(nombre=categoria)[0]
            ubi = Ubicacion.objects.create(nombre=ubicacion)
            for n, (nombre, precio, mensual, minimo) in enumerate(items, start=1):
                codigo = f"P{n_categoria}{n:02d}"
                producto = Producto.objects.create(
                    codigo=codigo, codigo_qr=f"CS-{codigo}", nombre=nombre, categoria=cat, ubicacion=ubi,
                    precio_referencia=precio, stock_minimo=minimo,
                )
                Stock.objects.create(producto=producto, cantidad=0)
                costo = round(precio * azar.uniform(0.55, 0.7) / 10) * 10
                ProveedorProducto.objects.create(proveedor=proveedores[proveedor], producto=producto,
                                                 codigo_proveedor=f"{proveedor[:3].upper()}-{1000 + producto.id}", ultimo_precio=costo)
                productos.append({"obj": producto, "proveedor": proveedores[proveedor], "costo": costo,
                                  "mensual": mensual, "vida": vida})

        clp = Moneda.objects.get(codigo="CLP")
        hoy = timezone.localdate()
        for i in range(MESES + 1):  # 12 meses completos más el mes actual hasta ayer
            anio, mes = divmod(hoy.year * 12 + hoy.month - 1 - (MESES - i), 12)
            inicio = hoy.replace(year=anio, month=mes + 1, day=1)
            es_actual = i == MESES
            crecimiento = 1 + 0.06 * i  # el negocio crece ~6% al mes
            # Una compra por semana (días 3, 10, 17 y 24), un cuarto de lo que se vende al mes cada una.
            # En el mes actual, la compra que aún no llega se adelanta a ayer, para que "Hoy" y "7 días" tengan datos.
            for n_compra, dia_compra in enumerate((3, 10, 17, 24)):
                dia = inicio.replace(day=dia_compra)
                if es_actual and dia >= hoy:
                    if n_compra > 0 or hoy.day == 1:
                        continue
                    dia = hoy - timedelta(days=1)
                self.compras_del_dia(dia, i == 0 and n_compra == 0, es_actual, crecimiento, productos, encargados, clp, hoy)
            for dia in DIAS_VENTA:
                fecha = inicio.replace(day=dia) if dia <= 28 or inicio.month != 2 else None
                if fecha is None or fecha > hoy:
                    continue
                self.ventas_del_dia(fecha, hoy, crecimiento, productos, vendedores)
            if es_actual and hoy.day not in DIAS_VENTA:
                self.ventas_del_dia(hoy, hoy, crecimiento, productos, vendedores)  # ventas de esta mañana

        self.cotizaciones_pendientes(productos, encargados, clp)

    def compras_del_dia(self, dia, inicial, es_actual, crecimiento, productos, encargados, moneda, hoy):
        """Una orden por proveedor: cotización → aprobada → entrada completa (queda RECIBIDA)."""
        if dia >= hoy:
            return
        por_proveedor = {}
        for p in productos:
            if es_actual and p["obj"].nombre in SIN_REPOSICION:
                continue
            if p["obj"].nombre in DETENIDOS and (hoy - dia).days < 60:
                continue
            # La primera compra trae el stock inicial; después se compra lo que se vende, con variación.
            factor = 2.5 if inicial else crecimiento * azar.uniform(0.9, 1.15) / 4
            por_proveedor.setdefault(p["proveedor"], []).append((p, max(1, round(p["mensual"] * factor))))

        for n, (proveedor, lineas) in enumerate(por_proveedor.items(), start=1):
            encargado = azar.choice(encargados)
            antes = ultimos_ids()
            cotizacion = Cotizacion.objects.create(
                numero=f"OC-{dia:%Y%m%d}-{n:02d}", proveedor=proveedor, moneda=moneda, fecha=dia,
                estado=servicio_inventario.estado_cotizacion("REGISTRADA"), creado_por=encargado,
            )
            HistorialEstadoCotizacion.objects.create(cotizacion=cotizacion, estado_nuevo=cotizacion.estado, usuario=encargado)
            for p, cantidad in lineas:
                DetalleCotizacion.objects.create(cotizacion=cotizacion, producto=p["obj"], cantidad=cantidad, precio_unitario=p["costo"])
            servicio_inventario.cambiar_estado_cotizacion(cotizacion, "APROBADA", encargado)
            detalles = [{"producto": p["obj"].id, "cantidad": cantidad, "fecha_vencimiento": vencimiento(p, dia, hoy)}
                        for p, cantidad in lineas]
            entrada = servicio_inventario.registrar_entrada(encargado, cotizacion.id, detalles, "Recepción de orden de compra")
            auditar(encargado, "COTIZACION_APROBADA", "cotizaciones", cotizacion.id, {"motivo": ""})
            auditar(encargado, "ENTRADA_REGISTRADA", "entradas", entrada.id, {"cotizacion": cotizacion.id, "lineas": len(lineas)})
            mover_al_pasado(antes, dia, hora=9 + n % 3)

    def ventas_del_dia(self, fecha, hoy, crecimiento, productos, vendedores):
        """Ventas de mostrador del día: cada producto se vende en ~40% de los días, sin superar el stock."""
        antes = ultimos_ids()
        for vendedor in azar.sample(vendedores, k=min(3, len(vendedores))):
            auditar(vendedor, "LOGIN", "usuarios", vendedor.id)
        for p in productos:
            if p["obj"].nombre in DETENIDOS and (hoy - fecha).days < 60:
                continue
            if azar.random() > 0.4:
                continue
            cantidad = max(1, round(p["mensual"] * crecimiento / (len(DIAS_VENTA) * 0.4) * azar.uniform(0.5, 1.5)))
            stock = Stock.objects.get(producto=p["obj"]).cantidad
            cantidad = min(cantidad, stock - 1 if p["obj"].nombre in SIN_REPOSICION else stock)
            if cantidad <= 0:
                continue
            vendedor = azar.choice(vendedores)
            salida, restante, _ = servicio_inventario.registrar_salida(vendedor, p["obj"].codigo_qr, cantidad, "Venta de mostrador")
            auditar(vendedor, "SALIDA_REGISTRADA", "salidas", salida.id,
                    {"producto_id": p["obj"].id, "cantidad": cantidad, "stock_restante": restante})
        # Hoy las ventas quedan en una hora que ya pasó.
        hora = azar.randint(10, 18) if fecha < hoy else max(8, timezone.localtime().hour - 1)
        mover_al_pasado(antes, fecha, hora)

    def cotizaciones_pendientes(self, productos, encargados, moneda):
        """Algunas órdenes de esta semana sin cerrar, para mostrar el flujo en vivo."""
        registrada = servicio_inventario.estado_cotizacion("REGISTRADA")
        for numero, estado in (("OC-PEND-01", None), ("OC-PEND-02", "APROBADA"), ("OC-PEND-03", "ANULADA")):
            encargado = azar.choice(encargados)
            lineas = azar.sample(productos, k=4)
            cotizacion = Cotizacion.objects.create(numero=numero, proveedor=lineas[0]["proveedor"], moneda=moneda,
                                                   estado=registrada, creado_por=encargado)
            HistorialEstadoCotizacion.objects.create(cotizacion=cotizacion, estado_nuevo=registrada, usuario=encargado)
            for p in lineas:
                DetalleCotizacion.objects.create(cotizacion=cotizacion, producto=p["obj"],
                                                 cantidad=p["mensual"] * 2, precio_unitario=p["costo"])
            if estado:
                servicio_inventario.cambiar_estado_cotizacion(cotizacion, estado, encargado, "Proveedor sin stock" if estado == "ANULADA" else "")


def digito_verificador(rut):
    suma, factor = 0, 2
    for d in reversed(str(rut)):
        suma += int(d) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - suma % 11
    return {11: "0", 10: "K"}.get(resto, str(resto))


def vencimiento(producto, llegada, hoy):
    """Los productos que vencen lo hacen 'vida' días después de llegar; si eso ya pasó, vencen en pocos días."""
    if not producto["vida"]:
        return None
    vence = llegada + timedelta(days=producto["vida"])
    return str(max(vence, hoy + timedelta(days=azar.randint(3, 20))))


def auditar(usuario, accion, entidad, entidad_id=None, detalle=None):
    BitacoraAuditoria.objects.create(usuario=usuario, accion=accion, entidad=entidad, entidad_id=entidad_id,
                                     detalle=detalle, ip=f"192.168.1.{20 + usuario.id % 30}")


def ultimos_ids():
    return {modelo: modelo.objects.aggregate(ultimo=Max("id"))["ultimo"] or 0 for modelo, _ in CAMPOS_FECHA}


def mover_al_pasado(antes, dia, hora):
    """Cambia la fecha de todo lo creado después de 'antes' al día indicado."""
    momento = timezone.make_aware(datetime.combine(dia, time(hora, azar.randint(0, 59))))
    for modelo, campo in CAMPOS_FECHA:
        modelo.objects.filter(id__gt=antes[modelo]).update(**{campo: dia if campo == "fecha_llegada" else momento})
