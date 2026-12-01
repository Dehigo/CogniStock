from datetime import timedelta

from django.core.management import call_command
from django.db.models import Sum
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from api.models import Lote, Moneda, Producto, Proveedor, Rol, Stock, Ubicacion, Usuario


def en_dias(dias):
    return timezone.localdate() + timedelta(days=dias)


class LotesTests(TestCase):
    """Fecha de llegada y vencimiento por lote, y salidas FEFO (propuestas RB-P08 a RB-P11)."""

    @classmethod
    def setUpTestData(cls):
        call_command("cargar_catalogos", verbosity=0)
        cls.encargado = Usuario.objects.create_user(
            email="encargado@cognistock.cl", password="clave-segura-123", nombre="Encargado",
            rol=Rol.objects.get(nombre=Rol.ENCARGADO),
        )
        cls.proveedor = Proveedor.objects.create(nombre="Distribuidora Sur")
        cls.clp = Moneda.objects.get(codigo="CLP")

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.encargado)
        self.leche = Producto.objects.create(codigo="LEC-01", codigo_qr="QR-LEC", nombre="Leche", stock_minimo=0)
        Stock.objects.create(producto=self.leche, cantidad=0)

    def cotizacion_aprobada(self, cantidad=100):
        self.numero = getattr(self, "numero", 0) + 1
        datos = {"numero": f"COT-{self.numero}", "proveedor": self.proveedor.id, "moneda": self.clp.id,
                 "detalles": [{"producto": self.leche.id, "cantidad": cantidad, "precio_unitario": "900"}]}
        cid = self.client.post("/api/cotizaciones/", datos, format="json").data["id"]
        self.client.post(f"/api/cotizaciones/{cid}/estado/", {"estado": "APROBADA"}, format="json")
        return cid

    def entrar(self, cantidad, vencimiento=None):
        detalle = {"producto": self.leche.id, "cantidad": cantidad, "fecha_vencimiento": vencimiento}
        return self.client.post("/api/entradas/", {"cotizacion": self.cotizacion_aprobada(), "detalles": [detalle]},
                                format="json")

    def salir(self, cantidad):
        return self.client.post("/api/salidas/", {"codigo_qr": "QR-LEC", "cantidad": cantidad}, format="json")

    def stock_igual_a_lotes(self):
        stock = Stock.objects.get(producto=self.leche).cantidad
        lotes = Lote.objects.filter(producto=self.leche).aggregate(total=Sum("cantidad_actual"))["total"] or 0
        self.assertEqual(stock, lotes)

    def test_entrada_crea_lote_con_llegada_y_vencimiento(self):
        r = self.entrar(20, str(en_dias(30)))
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["detalles"][0]["fecha_vencimiento"], str(en_dias(30)))
        lote = Lote.objects.get()
        self.assertEqual((lote.fecha_llegada, lote.cantidad_inicial, lote.cantidad_actual), (timezone.localdate(), 20, 20))
        self.stock_igual_a_lotes()

    def test_entrada_sin_vencimiento_es_valida(self):
        r = self.entrar(5)
        self.assertEqual(r.status_code, 201, r.data)
        self.assertIsNone(Lote.objects.get().fecha_vencimiento)

    def test_vencimiento_pasado_o_invalido_se_rechaza_sin_cambiar_nada(self):
        for vencimiento in [str(timezone.localdate()), str(en_dias(-3)), "31-12-2030"]:
            r = self.entrar(5, vencimiento)
            self.assertEqual(r.status_code, 400, vencimiento)
            self.assertEqual(r.data["resultado"], "VENCIMIENTO_INVALIDO")
        self.assertFalse(Lote.objects.exists())
        self.assertEqual(Stock.objects.get(producto=self.leche).cantidad, 0)

    def test_salida_usa_primero_el_lote_que_vence_antes(self):  # FEFO
        self.entrar(10)  # sin vencimiento: sale al final
        self.entrar(10, str(en_dias(60)))
        self.entrar(10, str(en_dias(10)))
        r = self.salir(15)
        self.assertEqual(r.status_code, 201, r.data)
        quedan = dict(Lote.objects.values_list("fecha_vencimiento", "cantidad_actual"))
        self.assertEqual(quedan, {en_dias(10): 0, en_dias(60): 5, None: 10})
        self.assertEqual(r.data["advertencia"], "")
        self.stock_igual_a_lotes()

    def test_salida_de_lote_vencido_avisa(self):
        Lote.objects.create(producto=self.leche, fecha_llegada=en_dias(-20), fecha_vencimiento=en_dias(-1),
                            cantidad_inicial=4, cantidad_actual=4)
        Stock.objects.filter(producto=self.leche).update(cantidad=4)
        r = self.salir(3)
        self.assertEqual(r.status_code, 201, r.data)
        self.assertIn("3 unidad(es)", r.data["advertencia"])
        self.stock_igual_a_lotes()

    def test_listado_de_lotes_por_vencer_vencidos_y_resumen(self):
        self.entrar(10, str(en_dias(5)))   # por vencer (aviso de 15 días por defecto)
        self.entrar(10, str(en_dias(90)))  # lejos
        Lote.objects.create(producto=self.leche, fecha_llegada=en_dias(-20), fecha_vencimiento=en_dias(-1),
                            cantidad_inicial=2, cantidad_actual=2)
        self.assertEqual(len(self.client.get("/api/lotes/").data), 3)
        self.assertEqual(len(self.client.get("/api/lotes/", {"estado": "por_vencer"}).data), 1)
        self.assertEqual(len(self.client.get("/api/lotes/", {"estado": "vencidos"}).data), 1)
        resumen = self.client.get("/api/resumen/").data
        self.assertEqual((resumen["lotes_por_vencer"], resumen["lotes_vencidos"]), (1, 1))


class UbicacionesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_catalogos", verbosity=0)
        cls.encargado = Usuario.objects.create_user(
            email="encargado@cognistock.cl", password="clave-segura-123", nombre="Encargado",
            rol=Rol.objects.get(nombre=Rol.ENCARGADO),
        )
        cls.operativo = Usuario.objects.create_user(
            email="operativo@cognistock.cl", password="clave-segura-123", nombre="Operativo",
            rol=Rol.objects.get(nombre=Rol.OPERATIVO),
        )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.encargado)

    def test_crear_ubicacion_y_asignarla_a_un_producto(self):
        r = self.client.post("/api/ubicaciones/", {"nombre": "Bodega 1 - Pasillo A"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        ubicacion = r.data["id"]
        r = self.client.post("/api/productos/", {"codigo": "MAR-01", "nombre": "Martillo", "ubicacion": ubicacion},
                             format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["ubicacion_nombre"], "Bodega 1 - Pasillo A")
        self.assertEqual(len(self.client.get("/api/productos/", {"ubicacion": ubicacion}).data), 1)

        # El operativo la ve al escanear, para saber dónde buscar el producto.
        qr = Producto.objects.get().codigo_qr
        self.client.force_authenticate(self.operativo)
        self.assertEqual(self.client.get("/api/productos/qr/", {"codigo_qr": qr}).data["ubicacion_nombre"],
                         "Bodega 1 - Pasillo A")

    def test_nombre_repetido_sin_importar_mayusculas(self):
        Ubicacion.objects.create(nombre="Estante 3")
        r = self.client.post("/api/ubicaciones/", {"nombre": "ESTANTE 3"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_ubicacion_inactiva_no_se_asigna(self):
        inactiva = Ubicacion.objects.create(nombre="Bodega vieja", activo=False)
        r = self.client.post("/api/productos/", {"codigo": "MAR-02", "nombre": "Martillo", "ubicacion": inactiva.id},
                             format="json")
        self.assertEqual(r.status_code, 400)

    def test_operativo_no_crea_ubicaciones(self):
        self.client.force_authenticate(self.operativo)
        r = self.client.post("/api/ubicaciones/", {"nombre": "Pasillo Z"}, format="json")
        self.assertEqual(r.status_code, 403)
