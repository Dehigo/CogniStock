from datetime import datetime, time, timedelta

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from api import servicio_inventario
from api.models import (
    AlertaStock,
    CategoriaProducto,
    Cotizacion,
    DetalleCotizacion,
    Entrada,
    HistorialEstadoCotizacion,
    Lote,
    Moneda,
    Movimiento,
    Producto,
    Proveedor,
    Rol,
    Salida,
    Stock,
    Ubicacion,
    Usuario,
)

# Usuarios de la demo. La contraseña es simple a propósito: solo para presentar, nunca en producción.
CLAVE = "password"
USUARIOS = [
    ("admin@cognistock.cl", "Admin", Rol.ADMINISTRADOR),
    ("encargado@cognistock.cl", "Encargado", Rol.ENCARGADO),
    ("vendedor@cognistock.cl", "Vendedor", Rol.OPERATIVO),
]

CATEGORIAS = ["Herramientas", "Fijaciones", "Pinturas", "Seguridad"]

# Dónde se guarda cada categoría en la bodega.
UBICACIONES = {
    "Herramientas": "Bodega 1 - Pasillo A - Estante 1",
    "Fijaciones": "Bodega 1 - Pasillo A - Estante 2",
    "Pinturas": "Bodega 1 - Pasillo B - Estante 1",
    "Seguridad": "Bodega 2 - Estante 1",
}

# Días hasta el vencimiento de lo que llega. La pintura vence pronto para que aparezca el aviso.
VENCIMIENTOS = {"PIN-01": 10, "GUA-01": 365}

PROVEEDORES = [
    ("Ferretería Sur Ltda.", "76123456-0", "ventas@ferreteriasur.cl"),
    ("Distribuidora Norte SpA", "77654321-7", "contacto@distnorte.cl"),
    ("Importadora Andes S.A.", "96512345-8", "pedidos@impandes.cl"),
]

# código, nombre, categoría, precio de referencia, stock mínimo
PRODUCTOS = [
    ("MAR-01", "Martillo carpintero 16 oz", "Herramientas", 8990, 5),
    ("DES-01", "Juego de destornilladores 6 piezas", "Herramientas", 12990, 4),
    ("TAL-01", "Taladro percutor 650 W", "Herramientas", 39990, 2),
    ("CLA-01", "Clavos 2 pulgadas caja 1 kg", "Fijaciones", 2490, 20),
    ("TOR-01", "Tornillos volcanita caja 100", "Fijaciones", 3290, 15),
    ("TAR-01", "Tarugos 8 mm bolsa 50", "Fijaciones", 1990, 10),
    ("PIN-01", "Pintura látex blanca 1 galón", "Pinturas", 14990, 6),
    ("BRO-01", "Brocha 2 pulgadas", "Pinturas", 1490, 10),
    ("GUA-01", "Guantes de cabritilla", "Seguridad", 2990, 8),
    ("LEN-01", "Lentes de seguridad", "Seguridad", 2490, 8),
]

# número, proveedor, {producto: cantidad cotizada}, {producto: cantidad que ya llegó}, aprobar
COTIZACIONES = [
    ("COT-2026-001", "Ferretería Sur Ltda.", {"MAR-01": 20, "DES-01": 10, "CLA-01": 100, "TOR-01": 60},
     {"MAR-01": 20, "DES-01": 10, "CLA-01": 100, "TOR-01": 60}, True),  # queda RECIBIDA
    ("COT-2026-002", "Distribuidora Norte SpA", {"PIN-01": 12, "BRO-01": 30, "GUA-01": 20},
     {"PIN-01": 6, "BRO-01": 30, "GUA-01": 10}, True),  # queda APROBADA con entrada parcial
    ("COT-2026-003", "Importadora Andes S.A.", {"TAL-01": 5, "TAR-01": 40, "LEN-01": 20},
     {}, False),  # queda REGISTRADA, para aprobar en vivo
]

# Historia para los indicadores del negocio: cada mes llega una compra y se vende todo lo que llegó.
# Unidades base por producto; cada mes se multiplican por su factor, para que se vea el crecimiento.
HISTORIA = {"MAR-01": 6, "DES-01": 3, "TAL-01": 2, "CLA-01": 30, "TOR-01": 20,
            "TAR-01": 15, "PIN-01": 5, "BRO-01": 10, "GUA-01": 8, "LEN-01": 6}
CRECIMIENTO = [1.0, 1.2, 1.4, 1.7, 2.0]  # del mes más antiguo (hace 5 meses) al mes pasado

# Lo que se crea en la historia y el campo de fecha que se mueve al pasado.
CAMPOS_FECHA = [(Cotizacion, "creado_en"), (HistorialEstadoCotizacion, "fecha"), (Entrada, "fecha"), (Lote, "fecha_llegada"),
                (Salida, "fecha"), (Movimiento, "fecha"), (AlertaStock, "creada_en")]

# Salidas del vendedor. Los clavos quedan bajo el mínimo para que aparezca una alerta.
SALIDAS = [("MAR-01", 4), ("CLA-01", 85), ("TOR-01", 10), ("BRO-01", 5), ("GUA-01", 3)]


class Command(BaseCommand):
    help = "Carga datos de demostración. Con --reiniciar borra TODA la base antes de cargarlos."

    def add_arguments(self, parser):
        parser.add_argument("--reiniciar", action="store_true", help="Borra todos los datos de la base antes de cargar.")

    def handle(self, *args, **options):
        if options["reiniciar"]:
            call_command("flush", interactive=False, verbosity=0)
        call_command("cargar_catalogos", verbosity=0)

        if Producto.objects.filter(codigo="MAR-01").exists():
            self.stdout.write("Los datos de demostración ya estaban cargados. Usa --reiniciar para empezar de cero.")
            return

        with transaction.atomic():
            self.cargar()
        self.stdout.write(self.style.SUCCESS(f"Datos de demostración cargados. Contraseña de los 3 usuarios: {CLAVE}"))

    def cargar(self):
        usuarios = {}
        for email, nombre, rol in USUARIOS:
            usuarios[rol] = Usuario.objects.filter(email=email).first() or Usuario.objects.create_user(
                email, CLAVE, nombre=nombre, rol=Rol.objects.get(nombre=rol)
            )
        encargado, vendedor = usuarios[Rol.ENCARGADO], usuarios[Rol.OPERATIVO]

        categorias = {nombre: CategoriaProducto.objects.get_or_create(nombre=nombre)[0] for nombre in CATEGORIAS}
        proveedores = {
            nombre: Proveedor.objects.create(nombre=nombre, rut=rut, email=email) for nombre, rut, email in PROVEEDORES
        }
        ubicaciones = {categoria: Ubicacion.objects.create(nombre=nombre) for categoria, nombre in UBICACIONES.items()}
        productos = {}
        for codigo, nombre, categoria, precio, minimo in PRODUCTOS:
            productos[codigo] = Producto.objects.create(
                codigo=codigo, codigo_qr=f"CS-{codigo}", nombre=nombre, categoria=categorias[categoria],
                ubicacion=ubicaciones[categoria], precio_referencia=precio, stock_minimo=minimo,
            )
            Stock.objects.create(producto=productos[codigo], cantidad=0)

        # El stock se mueve con el servicio central, igual que desde la web: así quedan movimientos y alertas.
        registrada = servicio_inventario.estado_cotizacion("REGISTRADA")
        clp = Moneda.objects.get(codigo="CLP")
        self.cargar_historia(encargado, vendedor, productos, proveedores["Ferretería Sur Ltda."], clp, registrada)
        for numero, proveedor, cotizado, llegado, aprobar in COTIZACIONES:
            cotizacion = Cotizacion.objects.create(
                numero=numero, proveedor=proveedores[proveedor], moneda=clp, estado=registrada, creado_por=encargado
            )
            for codigo, cantidad in cotizado.items():
                producto = productos[codigo]
                DetalleCotizacion.objects.create(
                    cotizacion=cotizacion, producto=producto, cantidad=cantidad, precio_unitario=producto.precio_referencia * 9 // 10
                )
            HistorialEstadoCotizacion.objects.create(cotizacion=cotizacion, estado_nuevo=registrada, usuario=encargado)
            if aprobar:
                servicio_inventario.cambiar_estado_cotizacion(cotizacion, "APROBADA", encargado)
            if llegado:
                detalles = [
                    {"producto": productos[codigo].id, "cantidad": cantidad, "fecha_vencimiento": vence(codigo)}
                    for codigo, cantidad in llegado.items()
                ]
                servicio_inventario.registrar_entrada(encargado, cotizacion.id, detalles, "Carga de demostración")

        for codigo, cantidad in SALIDAS:
            servicio_inventario.registrar_salida(vendedor, f"CS-{codigo}", cantidad, "Venta de mostrador")


    def cargar_historia(self, encargado, vendedor, productos, proveedor, moneda, registrada):
        """Cinco meses de compras y ventas por el servicio central; después solo se cambia su fecha al pasado."""
        hoy = timezone.localdate()
        for i, factor in enumerate(CRECIMIENTO):
            anio, mes = divmod(hoy.year * 12 + hoy.month - 1 - (len(CRECIMIENTO) - i), 12)
            inicio_mes = hoy.replace(year=anio, month=mes + 1, day=1)
            cantidades = {codigo: round(base * factor) for codigo, base in HISTORIA.items()}

            # La compra del mes, el día 5: cotización, aprobación y entrada completa (queda RECIBIDA).
            antes = ultimos_ids()
            cotizacion = Cotizacion.objects.create(
                numero=f"HIS-{inicio_mes:%Y-%m}", proveedor=proveedor, moneda=moneda, estado=registrada,
                creado_por=encargado, fecha=inicio_mes.replace(day=5),
            )
            for codigo, cantidad in cantidades.items():
                DetalleCotizacion.objects.create(cotizacion=cotizacion, producto=productos[codigo], cantidad=cantidad,
                                                 precio_unitario=productos[codigo].precio_referencia * 9 // 10)
            HistorialEstadoCotizacion.objects.create(cotizacion=cotizacion, estado_nuevo=registrada, usuario=encargado)
            servicio_inventario.cambiar_estado_cotizacion(cotizacion, "APROBADA", encargado)
            detalles = [{"producto": productos[codigo].id, "cantidad": cantidad} for codigo, cantidad in cantidades.items()]
            servicio_inventario.registrar_entrada(encargado, cotizacion.id, detalles, "Compra mensual")
            mover_al_pasado(antes, inicio_mes.replace(day=5))

            # Se vende todo lo que llegó, en tres tandas (días 8, 16 y 24), así el stock actual no cambia.
            for tanda, dia in enumerate((8, 16, 24)):
                antes = ultimos_ids()
                for codigo, cantidad in cantidades.items():
                    parte = cantidad // 3 if tanda < 2 else cantidad - 2 * (cantidad // 3)
                    if parte > 0:
                        servicio_inventario.registrar_salida(vendedor, f"CS-{codigo}", parte, "Venta de mostrador")
                mover_al_pasado(antes, inicio_mes.replace(day=dia))


def ultimos_ids():
    return {modelo: modelo.objects.aggregate(ultimo=Max("id"))["ultimo"] or 0 for modelo, _ in CAMPOS_FECHA}


def mover_al_pasado(antes, dia):
    """Cambia la fecha de todo lo creado después de 'antes' al día indicado, a las 11:00."""
    momento = timezone.make_aware(datetime.combine(dia, time(11, 0)))
    for modelo, campo in CAMPOS_FECHA:
        valor = dia if campo == "fecha_llegada" else momento
        modelo.objects.filter(id__gt=antes[modelo]).update(**{campo: valor})


def vence(codigo):
    dias = VENCIMIENTOS.get(codigo)
    return str(timezone.localdate() + timedelta(days=dias)) if dias else None
